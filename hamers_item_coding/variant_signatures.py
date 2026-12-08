"""Inspect and reconcile signatures after native Item Attribute value updates."""

import hashlib
import json

import frappe
from frappe import _

from hamers_item_coding.setup import SIGNATURE_FIELD, TYPE_FIELD, VALUES_FIELD
from hamers_item_coding.specifications import TYPE_DOCTYPE, active_specifications, technical_signature, variant_mapping_problems

MAX_VARIANTS = 500


def inspect(attribute: str, lock: bool = False) -> dict:
    attribute_doc = frappe.get_doc("Item Attribute", attribute)
    attribute_doc.check_permission("read")
    variant_attribute = frappe.qb.DocType("Item Variant Attribute")
    item_table = frappe.qb.DocType("Item")
    names = (frappe.qb.from_(variant_attribute).join(item_table)
             .on(variant_attribute.parent == item_table.name)
             .select(item_table.name).distinct()
             .where((variant_attribute.attribute == attribute) & (variant_attribute.parenttype == "Item")
                    & item_table.variant_of.isnotnull() & (item_table.variant_of != "")
                    & item_table[TYPE_FIELD].isnotnull() & (item_table[TYPE_FIELD] != ""))
             .orderby(item_table.name).limit(MAX_VARIANTS + 1)).run(pluck=True)
    if len(names) > MAX_VARIANTS:
        frappe.throw(_("More than 500 coded Variants use this attribute. Review this operation before continuing."))
    report = {"items": [], "conflicts": [], "revision": ""}
    types = sorted(set(frappe.db.get_value("Item", name, TYPE_FIELD) for name in names) - {None, ""})
    if lock:
        for name in types:
            frappe.get_doc(TYPE_DOCTYPE, name, for_update=True)
    digest = hashlib.sha256()
    desired = {}
    for name in names:
        item = frappe.get_doc("Item", name, for_update=lock)
        if not item.variant_of or not item.get(TYPE_FIELD):
            continue
        item.check_permission("write" if lock else "read")
        coding_type = frappe.get_doc(TYPE_DOCTYPE, item.get(TYPE_FIELD))
        definitions = active_specifications(coding_type)
        problems = variant_mapping_problems(item, definitions)
        signature = technical_signature(item, coding_type.name, item.get(VALUES_FIELD))
        current = item.get(SIGNATURE_FIELD)
        digest.update(json.dumps([name, item.modified, coding_type.modified, signature, current, problems],
                                 sort_keys=True, default=str).encode())
        if problems:
            report["conflicts"].append({"item": name, "mapping_conflicts": problems})
        if signature and signature in desired:
            report["conflicts"].append({"item": name, "duplicate_of": desired[signature]})
        if signature:
            desired[signature] = name
            existing = frappe.db.get_value("Item", {SIGNATURE_FIELD: signature}, "name")
            if existing and existing != name:
                report["conflicts"].append({"item": name, "duplicate_of": existing})
        if current != signature:
            report["items"].append({"item": name, "stored": current, "expected": signature})
    report["revision"] = digest.hexdigest()
    return report


def apply_checked(attribute: str, revision: str | None = None) -> dict:
    report = inspect(attribute, lock=True)
    if revision is not None and report["revision"] != revision:
        frappe.throw(_("The affected Items changed. Run the diagnostic again."))
    if report["conflicts"]:
        frappe.throw(_("Resolve mapped specification or duplicate conflicts before updating signatures."))
    for row in report["items"]:
        frappe.db.set_value("Item", row["item"], SIGNATURE_FIELD, row["expected"])
    return report


def on_attribute_update(doc, method=None):
    from erpnext.controllers.item_variant import get_attribute_value_renames

    if get_attribute_value_renames(doc):
        apply_checked(doc.name)


@frappe.whitelist(methods=["POST"])
def diagnostic(attribute: str) -> dict:
    frappe.only_for("System Manager")
    return inspect(attribute)


@frappe.whitelist(methods=["POST"])
def repair(attribute: str, revision: str) -> dict:
    frappe.only_for("System Manager")
    if not revision:
        frappe.throw(_("Run the diagnostic before repairing signatures."))
    return apply_checked(attribute, revision)
