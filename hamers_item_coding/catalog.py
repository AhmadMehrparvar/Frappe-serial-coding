import json
import re
from pathlib import Path

import frappe
from frappe import _
from frappe.utils import cint

from hamers_item_coding.approved_prefixes import HISTORICAL_SERIALS
from hamers_item_coding.series import CODE, lock_series
from hamers_item_coding.setup import TYPE_FIELD, VALUES_FIELD
from hamers_item_coding.specifications import TYPE_DOCTYPE, get_prefix

FAMILY = re.compile(r"([0-9]{3})(?:\s*\|\s*(\S.*))?")
SUBFAMILY = re.compile(r"([0-9]{6})(?:\s*\|\s*(\S.*))?")


def validate_group(item_group, prefix):
    group = frappe.get_doc("Item Group", item_group)
    match = SUBFAMILY.fullmatch(group.name)
    parent = FAMILY.fullmatch(group.parent_item_group or "")
    if group.is_group or not match or not parent or match[1] != prefix or parent[1] != prefix[:3]:
        frappe.throw(
            _("Select the existing leaf Item Group with prefix {0}, under its three-digit family.").format(
                prefix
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
    prefixes = frappe.get_all(TYPE_DOCTYPE, filters={"item_group": ["in", groups]}, pluck="name")
    for prefix in sorted(prefixes):
        if (lock_series(prefix) or 0) > 0 or frappe.db.exists("Item", {TYPE_FIELD: prefix}):
            frappe.throw(_("Item Group for issued prefix {0} can only change through a formal migration.").format(prefix))


def seed_types_from_item_groups():
    """Create types from the existing ERPNext family/subfamily tree."""
    counts = {"created": 0, "existing": 0}
    groups = frappe.get_all(
        "Item Group", filters={"is_group": 0}, fields=["name", "parent_item_group"], order_by="name"
    )
    for group in groups:
        match = SUBFAMILY.fullmatch(group.name)
        parent = FAMILY.fullmatch(group.parent_item_group or "")
        if not match or not parent:
            continue
        prefix, title = match.groups()
        if prefix not in HISTORICAL_SERIALS:
            continue
        if parent[1] != prefix[:3]:
            frappe.throw(
                _("The family of Item Group {0} does not match its code.").format(
                    frappe.utils.escape_html(group.name)
                )
            )
        if frappe.db.exists(TYPE_DOCTYPE, prefix):
            if frappe.db.get_value(TYPE_DOCTYPE, prefix, "item_group") != group.name:
                frappe.throw(_("More than one Item Group uses prefix {0}.").format(prefix))
            counts["existing"] += 1
            continue
        frappe.get_doc(
            {
                "doctype": TYPE_DOCTYPE,
                "type_title": title or prefix,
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
