import json
from pathlib import Path

import frappe
from frappe import _
from frappe.utils import cint

from hamers_item_coding.series import CODE
from hamers_item_coding.setup import TYPE_FIELD, VALUES_FIELD
from hamers_item_coding.specifications import TYPE_DOCTYPE, get_prefix

PREFIX_DOCTYPE = "HPI Catalog Prefix"


def get_leaf(item_group, *, for_update=False):
    group = frappe.db.get_value(
        "Item Group", item_group, ["name", "is_group", "parent_item_group"], as_dict=True,
        for_update=for_update,
    )
    if not group or group.is_group or not group.parent_item_group:
        frappe.throw(_("Select a leaf Item Group with a parent group."))
    return group


def validate_group(item_group, prefix):
    coding_type = frappe.get_doc(TYPE_DOCTYPE, prefix)
    if item_group != coding_type.item_group:
        frappe.throw(_("Select the Item Group approved for prefix {0}.").format(prefix))
    validate_approved_group(coding_type)


def validate_approved_group(coding_type):
    group = get_leaf(coding_type.item_group)
    if group.parent_item_group != coding_type.approved_parent_group:
        frappe.throw(_("The approved parent of prefix {0} has changed. Reconcile ownership first.").format(
            coding_type.name
        ))


def get_prefix_baseline(prefix):
    return frappe.db.get_value(
        PREFIX_DOCTYPE, prefix,
        ["expected_leaf", "expected_parent", "historical_floor", "retired"],
        as_dict=True,
    )


def matches_baseline(group, baseline):
    return (
        group and not group.is_group and group.name == baseline.expected_leaf
        and group.parent_item_group == baseline.expected_parent
    )


def find_conflicting_item(prefix, item_group):
    item = frappe.qb.DocType("Item")
    records = (
        frappe.qb.from_(item)
        .select(item.name, item.item_code, item.item_group, item[TYPE_FIELD])
        .where(
            item.name.like(f"{prefix}%") | item.item_code.like(f"{prefix}%") | (item[TYPE_FIELD] == prefix)
        )
        .run(as_dict=True)
    )
    for record in records:
        belongs = any(
            code and CODE.fullmatch(code) and code.startswith(prefix)
            for code in (record.name, record.item_code)
        )
        recorded_type = record.get(TYPE_FIELD)
        if (belongs or recorded_type == prefix) and (
            record.item_group != item_group or (recorded_type and recorded_type != prefix)
        ):
            return record.name


def protect_group_structure(doc, method=None):
    previous = doc.get_doc_before_save()
    if previous and (
        doc.item_group_name != previous.item_group_name
        or (doc.parent_item_group or "") != (previous.parent_item_group or "")
        or cint(doc.is_group) != cint(previous.is_group)
    ):
        protect_approved_group(doc.name)


def protect_group_rename(doc, method, old_name, new_name, merge=False):
    from hamers_item_coding.group_titles import rename_is_authorized

    if rename_is_authorized(doc, old_name, new_name, merge):
        return
    protect_approved_group(old_name)
    if merge:
        protect_approved_group(new_name)


def protect_approved_group(group_name):
    if (frappe.db.exists(TYPE_DOCTYPE, {"item_group": group_name})
        or frappe.db.exists(TYPE_DOCTYPE, {"approved_parent_group": group_name})
        or frappe.db.exists(PREFIX_DOCTYPE, {"expected_leaf": group_name, "retired": 0})
        or frappe.db.exists(PREFIX_DOCTYPE, {"expected_parent": group_name, "retired": 0})):
        frappe.throw(_("An approved Item Group or its parent requires a formal migration."))


def seed_types_from_item_groups():
    """Create missing types for the stored baseline where the exact tree already exists."""
    counts = {"created": 0, "existing": 0, "conflicts": []}
    for baseline in frappe.get_all(
        PREFIX_DOCTYPE, filters={"retired": 0},
        fields=["name", "expected_leaf", "expected_parent", "historical_floor"], order_by="name",
    ):
        if current := frappe.db.get_value(
            TYPE_DOCTYPE, baseline.name, ["item_group", "ownership_conflict"], as_dict=True
        ):
            counts["existing"] += 1
            if current.ownership_conflict:
                counts["conflicts"].append(baseline.name)
            continue
        group = frappe.db.get_value(
            "Item Group", baseline.expected_leaf, ["name", "parent_item_group", "is_group"], as_dict=True
        )
        if not group:
            continue
        if not matches_baseline(group, baseline):
            counts["conflicts"].append(baseline.name)
            continue
        coding_type = frappe.get_doc({
            "doctype": TYPE_DOCTYPE,
            "type_title": group.name.split(" | ", 1)[1],
            "family_code": baseline.name[:3],
            "subfamily_code": baseline.name[3:],
            "item_group": group.name,
        }).insert()
        counts["created"] += 1
        if coding_type.ownership_conflict:
            counts["conflicts"].append(baseline.name)
    return counts


def import_existing_catalog(path):
    """Preserve approved Item Codes from a trusted local JSON catalog via bench execute."""
    with Path(path).open(encoding="utf-8-sig") as source:
        records = json.load(source)
    if not isinstance(records, list):
        frappe.throw(_("The catalog file must contain a JSON array."))

    by_code = {}
    for record in records:
        code = record.get("item_code") if isinstance(record, dict) else None
        if not isinstance(code, str) or not CODE.fullmatch(code) or code[6:] == "0000":
            frappe.throw(_("Every existing catalog row must have an approved ten-digit Item Code."))
        get_prefix(code[:3], code[3:6])
        if code in by_code:
            frappe.throw(_("Catalog Item Code {0} appears twice.").format(code))
        by_code[code] = record

    result = {"created": 0, "existing": 0}
    for code, record in sorted(by_code.items()):
        prefix = code[:6]
        item_group = frappe.db.get_value(TYPE_DOCTYPE, prefix, "item_group")
        if not item_group:
            frappe.throw(_("Create the Item Coding Type for prefix {0} first.").format(prefix))
        if record.get("item_group") and record["item_group"] != item_group:
            frappe.throw(
                _("The Item Group in the catalog does not match the prefix of Item {0}.").format(code)
            )
        if frappe.db.exists("Item", code):
            item = frappe.get_doc("Item", code)
            if (
                item.get(TYPE_FIELD) != prefix
                or item.item_group != item_group
                or item.item_name != record.get("item_name")
                or item.stock_uom != record.get("stock_uom")
            ):
                frappe.throw(_("Existing Item {0} conflicts with the catalog row.").format(code))
            result["existing"] += 1
            continue

        fields = {**record, "doctype": "Item", TYPE_FIELD: prefix, "item_group": item_group}
        if "specifications" in fields:
            fields[VALUES_FIELD] = fields.pop("specifications")
        fields.pop("name", None)
        item = frappe.get_doc(fields)
        item.flags.hpi_catalog_code = code
        item.insert()
        result["created"] += 1
    return result
