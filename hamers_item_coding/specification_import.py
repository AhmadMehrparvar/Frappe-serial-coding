"""Apply one sparse, explicitly reviewed specification import row."""

import frappe
from frappe import _
from frappe.utils import cint

from hamers_item_coding.import_staging import save_result
from hamers_item_coding.specification_migration import migrate
from hamers_item_coding.specifications import DEFINITION_FIELDS, KEY, TYPE_DOCTYPE, get_specifications

DOCTYPE = "HPI Specification Import"
EDIT_FIELDS = set(DEFINITION_FIELDS) - {"attribute_key", "retired"}


def load_row(name, lock=False):
    frappe.only_for("System Manager")
    frappe.has_permission(DOCTYPE, "import", throw=True)
    row = frappe.get_doc(DOCTYPE, name, for_update=lock)
    row.check_permission("write")
    return row


def proposal(row, lock):
    template = frappe.get_doc(TYPE_DOCTYPE, row.coding_type, for_update=lock)
    template.check_permission("write")
    definitions = {d["attribute_key"]: d for d in get_specifications(template)}
    key = row.attribute_key or ""
    if not KEY.fullmatch(key):
        frappe.throw(_("Enter a valid specification key."))
    try:
        changes = frappe.parse_json(row.changes or "{}")
    except (ValueError, TypeError):
        frappe.throw(_("Changes must be a JSON object."))
    if not isinstance(changes, dict) or set(changes) - EDIT_FIELDS:
        frappe.throw(_("Changes contain unsupported definition fields."))
    if any(not isinstance(value, str) for field, value in changes.items() if field != "required_value"):
        frappe.throw(_("Definition values must be text, except Required Value."))
    current = definitions.get(key)
    if row.operation == "Add":
        if current:
            frappe.throw(_("This specification key already exists."))
        definitions[key] = {"attribute_key": key, **changes}
    elif row.operation in ("Change", "Retire"):
        if not current or current["retired"]:
            frappe.throw(_("Select an existing, active specification."))
        if row.operation == "Retire":
            if changes or row.conversion_factor:
                frappe.throw(_("A retirement cannot also change the definition or unit."))
            current.update(retired=1, required_value=0)
        else:
            if not changes:
                frappe.throw(_("Specify the fields to change."))
            current.update(changes)
    else:
        frappe.throw(_("Select Add, Change or Retire."))
    if "required_value" in changes and str(changes["required_value"]) not in ("0", "1"):
        frappe.throw(_("Required Value must be 0 or 1."))
    if "required_value" in changes:
        definitions[key]["required_value"] = cint(changes["required_value"])
    factors = {key: row.conversion_factor} if row.conversion_factor else None
    return list(definitions.values()), factors


@frappe.whitelist(methods=["POST"])
def preview(name):
    row = load_row(name)
    if row.status == "Applied":
        return {"status": "Applied", "result": row.result}
    definitions, factors = proposal(row, lock=False)
    return migrate(row.coding_type, definitions, factors, allow_retirement=True)


@frappe.whitelist(methods=["POST"])
def apply(name, revision):
    row = load_row(name, lock=True)
    if row.status == "Applied":
        return {"status": "Applied", "result": row.result}
    if not revision:
        frappe.throw(_("Preview the import row before applying it."))
    frappe.db.savepoint("hpi_specification_import")
    try:
        definitions, factors = proposal(row, lock=True)
        migrate(row.coding_type, definitions, factors, revision, allow_retirement=True)
    except frappe.ValidationError as exc:
        frappe.db.rollback(save_point="hpi_specification_import")
        frappe.clear_last_message()
        status, result = "Rejected", str(exc)
    else:
        status, result = "Applied", _("The specification and affected Items were synchronized.")
    save_result(DOCTYPE, row.name, status, result)
    return {"status": status, "result": result}
