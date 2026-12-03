import json
import re
from pathlib import Path

import frappe
from frappe import _
from frappe.utils import cint

from hamers_item_coding.approved_prefixes import APPROVED_GROUPS, FAMILY_TITLES
from hamers_item_coding.series import CODE, lock_series
from hamers_item_coding.setup import TYPE_FIELD, VALUES_FIELD
from hamers_item_coding.specifications import TYPE_DOCTYPE, get_prefix

SUBFAMILY = re.compile(r"([0-9]{6})(?:\s*\|\s*(\S.*))?")


def validate_group(item_group, prefix):
    validate_approved_group(frappe.get_doc("Item Group", item_group), prefix)


def validate_approved_group(group, prefix):
    title, _serial = APPROVED_GROUPS[prefix]
    family = prefix[:3]
    expected_group = f"{prefix} | {title}"
    expected_parent = f"{family} | {FAMILY_TITLES[family]}"
    if group.is_group or group.name != expected_group or group.parent_item_group != expected_parent:
        frappe.throw(
            _("Select the approved leaf Item Group {0} under {1}.").format(
                frappe.utils.escape_html(expected_group), frappe.utils.escape_html(expected_parent)
            )
        )


def protect_group_structure(doc, method=None):
    previous = doc.get_doc_before_save()
    if previous and (
        (doc.parent_item_group or "") != (previous.parent_item_group or "")
        or cint(doc.is_group) != cint(previous.is_group)
    ):
        protect_issued_group(doc.name)


def protect_group_rename(doc, method, old_name, new_name, merge=False):
    protect_issued_group(old_name)
    if merge:
        protect_issued_group(new_name)


def protect_issued_group(group_name):
    groups = [group_name]
    groups.extend(frappe.get_all("Item Group", filters={"parent_item_group": group_name}, pluck="name"))
    coding_types = frappe.get_all(
        TYPE_DOCTYPE, filters={"item_group": ["in", groups]}, fields=["name", "migration_status"], order_by="name"
    )
    for coding_type in coding_types:
        if has_coding_history(coding_type):
            frappe.throw(
                _("Item Group for issued or reconciled prefix {0} requires a formal migration.").format(
                    coding_type.name
                )
            )


def has_coding_history(coding_type):
    return (
        coding_type.migration_status == "Complete"
        or (lock_series(coding_type.name) or 0) > 0
        or bool(frappe.db.exists("Item", {TYPE_FIELD: coding_type.name}))
    )


def seed_types_from_item_groups():
    """Create types from the existing ERPNext family/subfamily tree."""
    counts = {"created": 0, "existing": 0}
    groups = frappe.get_all(
        "Item Group", filters={"is_group": 0}, fields=["name", "parent_item_group", "is_group"], order_by="name"
    )
    for group in groups:
        match = SUBFAMILY.fullmatch(group.name)
        if not match:
            continue
        prefix = match[1]
        if prefix not in APPROVED_GROUPS:
            continue
        validate_approved_group(group, prefix)
        if frappe.db.exists(TYPE_DOCTYPE, prefix):
            if frappe.db.get_value(TYPE_DOCTYPE, prefix, "item_group") != group.name:
                frappe.throw(_("More than one Item Group uses prefix {0}.").format(prefix))
            counts["existing"] += 1
            continue
        frappe.get_doc(
            {
                "doctype": TYPE_DOCTYPE,
                "type_title": APPROVED_GROUPS[prefix][0],
                "family_code": prefix[:3],
                "subfamily_code": prefix[3:],
                "item_group": group.name,
            }
        ).insert()
        counts["created"] += 1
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
