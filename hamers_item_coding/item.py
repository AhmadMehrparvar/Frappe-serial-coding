from contextvars import ContextVar

import frappe
from frappe import _
from frappe.utils import escape_html, get_link_to_form

from hamers_item_coding.allocation import record_issue
from hamers_item_coding.catalog import PREFIX_DOCTYPE, validate_approved_group
from hamers_item_coding.series import CODE, allocate_code, reserve_catalog_code
from hamers_item_coding.setup import LEGACY_CODE_FIELD, SIGNATURE_FIELD, TYPE_FIELD, VALUES_FIELD
from hamers_item_coding.specifications import (
    TYPE_DOCTYPE,
    active_specifications,
    align_variant_values,
    missing_required,
    prepare_values,
    technical_signature,
)


rename_permission = ContextVar("hpi_item_rename_permission", default=None)
move_permission = ContextVar("hpi_item_move_permission", default=None)


class CodedItem:
    def autoname(self):
        if code := self.flags.hpi_allocated_code:
            self.name = self.item_code = code
        else:
            super().autoname()

    def before_rename(self, old_name, new_name, merge=False):
        allowed = rename_permission.get()
        if (self.get(TYPE_FIELD) or is_reserved_code(new_name)) and (
            not allowed or allowed[0] is not self or allowed[1:] != (old_name, new_name, merge)
        ):
            frappe.throw(_("Items managed by ten-digit item coding cannot be renamed or merged."))
        return super().before_rename(old_name, new_name, merge)


def prepare_insert(doc, method=None):
    type_name = doc.get(TYPE_FIELD)
    if doc.variant_of:
        template_type = frappe.db.get_value("Item", doc.variant_of, TYPE_FIELD)
        if template_type and type_name and type_name != template_type:
            frappe.throw(_("A variant must use the coding type of its template."))
        type_name = template_type or type_name
    if not type_name and doc.item_group:
        type_name = frappe.db.get_value(TYPE_DOCTYPE, {"item_group": doc.item_group}, "name")
    if not type_name:
        frappe.throw(_("Select an Item Coding Type before saving."))
    coding_type = frappe.get_doc(TYPE_DOCTYPE, type_name, for_update=True)
    if coding_type.ownership_conflict:
        frappe.throw(_("Resolve the prefix ownership conflict before issuing or importing codes for {0}.").format(
            coding_type.name
        ))
    historical_serial = coding_type.historical_floor
    if coding_type.disabled:
        frappe.throw(_("This Item Coding Type is disabled for new Items."))
    if doc.item_group != coding_type.item_group:
        frappe.throw(
            _("Select the Item Group configured for this Item Coding Type: {0}.").format(
                frappe.utils.escape_html(coding_type.item_group)
            )
        )
    validate_approved_group(coding_type)

    # Populate the child table before Frappe assigns child document names.
    doc.set(TYPE_FIELD, coding_type.name)
    catalog_code = get_catalog_code(doc, coding_type, historical_serial)
    definitions = active_specifications(coding_type)
    values = prepare_values(align_variant_values(doc, doc.get(VALUES_FIELD), definitions), definitions,
                            allow_missing=bool(catalog_code))
    if catalog_code and any(not row["attribute_value"] for row in values):
        doc.set(SIGNATURE_FIELD, None)
    else:
        set_technical_signature(doc, technical_signature(doc, coding_type.name, values))
    doc.set(VALUES_FIELD, values)
    for row in doc.get(VALUES_FIELD):
        row.owner = doc.owner
        row.creation = doc.creation
        row.modified = doc.modified
        row.modified_by = doc.modified_by

    if catalog_code:
        code = reserve_catalog_code(
            coding_type.name, catalog_code, historical=doc.flags.hpi_historical_source
        )
    else:
        code = allocate_code(coding_type.name, minimum_current=historical_serial)
        if coding_type.migration_status != "Complete":
            coding_type.db_set("migration_status", "Complete")
    record_issue(code, coding_type.item_group, doc.flags.hpi_historical_source)
    doc.flags.hpi_allocated_code = code
    doc.item_code = code
    # An imported name or a native variant preview code is not the final identifier.
    doc.name = None


def get_catalog_code(doc, coding_type, historical_serial):
    imported_code = doc.get(LEGACY_CODE_FIELD)
    if imported_code:
        reference = doc.flags.updater_reference or {}
        if (
            not frappe.flags.in_import
            or reference.get("doctype") != "Data Import"
            or not frappe.has_permission("Item", "import")
        ):
            frappe.throw(_("Approved Legacy Item Code is only available in Item Data Import."))
        frappe.only_for("System Manager")
        if doc.item_code and doc.item_code != imported_code:
            frappe.throw(_("Item Code conflicts with Approved Legacy Item Code."))
        doc.set(LEGACY_CODE_FIELD, None)

    catalog_code = doc.flags.hpi_catalog_code or imported_code
    if catalog_code:
        if not doc.flags.hpi_historical_source and coding_type.migration_status != "Open":
            frappe.throw(_("Open catalog migration for this coding type before importing a legacy code."))
        return catalog_code

    if coding_type.migration_status == "Open" or (
        coding_type.migration_status != "Complete"
        and (historical_serial or coding_type.requires_reconciliation)
    ):
        frappe.throw(_("Complete catalog reconciliation before issuing new codes for prefix {0}.").format(coding_type.name))
    return None


def validate_item(doc, method=None):
    if doc.is_new():
        code = doc.flags.hpi_allocated_code
        if not code or doc.name != code or doc.item_code != code:
            frappe.throw(_("Item naming was overridden. Check competing Item naming rules or integrations."))
        return

    if doc.get(LEGACY_CODE_FIELD):
        frappe.throw(_("Approved Legacy Item Code is only available when inserting new Items."))
    old = doc.get_doc_before_save()
    old_type = old.get(TYPE_FIELD)
    allowed = move_permission.get()
    if allowed and allowed[0] is doc and allowed[1:] == (
        old.item_group, old_type, doc.item_group, doc.get(TYPE_FIELD), doc.name
    ) and doc.item_code == doc.name:
        set_technical_signature(doc, technical_signature(doc, doc.get(TYPE_FIELD), doc.get(VALUES_FIELD)))
        return
    if doc.get(TYPE_FIELD) != old_type:
        frappe.throw(_("The Item Coding Type cannot be changed on a saved Item."))
    if not old_type:
        if doc.item_code != old.item_code and is_reserved_code(doc.item_code):
            frappe.throw(_("This Item Code belongs to a reserved coding prefix."))
        if doc.get(VALUES_FIELD):
            frappe.throw(_("Technical specifications require an Item Coding Type."))
        doc.set(SIGNATURE_FIELD, None)
        return

    if doc.item_code != old.item_code or doc.item_group != old.item_group:
        frappe.throw(_("Item Code and Item Group cannot be changed on a coded Item."))
    old_rows = old.get(VALUES_FIELD)
    incoming = doc.get(VALUES_FIELD)
    if frappe.flags.in_import and (doc.flags.updater_reference or {}).get("doctype") == "Data Import":
        supplied = {row.attribute_key for row in incoming}
        incoming = [*incoming, *(row for row in old_rows if row.attribute_key not in supplied)]
    definitions = active_specifications(frappe.get_doc(TYPE_DOCTYPE, old_type))
    incoming = align_variant_values(doc, incoming, definitions)
    values = prepare_values(incoming, old_rows, allow_missing=missing_required(old_rows))
    for old_row, fields in zip(old_rows, values, strict=True):
        if old_row.required_value and old_row.attribute_value and not fields["attribute_value"]:
            frappe.throw(_("A required technical specification cannot be cleared."))
    signature = technical_signature(doc, old_type, values)
    if signature != old.get(SIGNATURE_FIELD):
        set_technical_signature(doc, signature)
    else:
        doc.set(SIGNATURE_FIELD, signature)
    # Use persisted child IDs and creation metadata, even if an API client
    # resubmits the table with different IDs or changes read-only columns.
    rows = []
    for old_row, fields in zip(old_rows, values, strict=True):
        row = old_row.as_dict()
        row.update(fields, modified=doc.modified, modified_by=doc.modified_by)
        rows.append(row)
    doc.set(VALUES_FIELD, rows)


def set_technical_signature(doc, signature):
    if signature:
        existing = frappe.db.get_value("Item", {SIGNATURE_FIELD: signature}, "name")
        if existing and (doc.is_new() or existing != doc.name):
            if frappe.has_permission("Item", "read", doc=existing):
                frappe.throw(duplicate_item_message(existing))
            frappe.throw(_("An Item with the same technical specifications already exists."))
    doc.set(SIGNATURE_FIELD, signature)


def duplicate_item_message(item_name):
    """Build an actionable validation message without exposing unreadable Items."""
    existing = frappe.get_doc("Item", item_name)
    rows = []
    for row in existing.get(VALUES_FIELD) or []:
        if row.retired or not row.attribute_value:
            continue
        label = escape_html(row.attribute_label or row.attribute_key)
        value = escape_html(row.attribute_value)
        unit = escape_html(row.unit or "")
        rows.append(_("{0}: {1} {2}").format(label, value, unit).strip())
    specifications = "<br>".join(rows) or _("No technical specifications")
    link = get_link_to_form("Item", existing.name, label=escape_html(existing.item_code or existing.name))
    return _("An Item with the same technical specifications already exists. Existing Item: {0}. Matching specifications: {1}").format(
        link, specifications
    )


def is_reserved_code(code):
    normalized = str(code or "").strip()
    if not CODE.fullmatch(normalized):
        return False
    prefix = normalized[:6]
    return (
        bool(frappe.db.exists(PREFIX_DOCTYPE, prefix))
        or bool(frappe.db.exists(TYPE_DOCTYPE, prefix))
    )
