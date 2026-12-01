import json
from pathlib import Path

import frappe
from frappe.custom.doctype.custom_field.custom_field import create_custom_fields
from frappe.custom.doctype.property_setter.property_setter import make_property_setter

from hamers_item_coding.specifications import (
    TYPE_DOCTYPE,
    get_prefix,
    get_specifications,
)

TYPE_FIELD = "custom_hpi_coding_type"
VALUES_FIELD = "custom_hpi_specifications"
SIGNATURE_FIELD = "custom_hpi_technical_signature"
LEGACY_CODE_FIELD = "custom_hpi_legacy_item_code"


def sync_item_metadata():
    create_custom_fields(
        {
            "Item": [
                {
                    "fieldname": TYPE_FIELD,
                    "fieldtype": "Link",
                    "label": "Item Coding Type",
                    "options": TYPE_DOCTYPE,
                    "insert_after": "item_group",
                    "in_standard_filter": 1,
                    "in_import_template": 1,
                },
                {
                    "fieldname": "custom_hpi_specifications_section",
                    "fieldtype": "Section Break",
                    "label": "Technical Specifications",
                    "insert_after": TYPE_FIELD,
                    "depends_on": f"eval:!!doc.{TYPE_FIELD}",
                },
                {
                    "fieldname": VALUES_FIELD,
                    "fieldtype": "Table",
                    "label": "Technical Specifications",
                    "options": "HPI Item Specification Value",
                    "insert_after": "custom_hpi_specifications_section",
                    "depends_on": f"eval:!!doc.{TYPE_FIELD}",
                },
                {
                    "fieldname": SIGNATURE_FIELD,
                    "fieldtype": "Data",
                    "label": "Technical Signature",
                    "insert_after": VALUES_FIELD,
                    "hidden": 1,
                    "read_only": 1,
                    "no_copy": 1,
                    "unique": 1,
                },
                {
                    "fieldname": LEGACY_CODE_FIELD,
                    "fieldtype": "Data",
                    "label": "Approved Legacy Item Code",
                    "insert_after": SIGNATURE_FIELD,
                    "in_import_template": 1,
                    "no_copy": 1,
                    "depends_on": "eval:false",
                },
            ]
        }
    )
    sync_item_properties()


def sync_item_properties(doc=None, method=None):
    for fieldname, prop in (("item_code", "reqd"), (None, "quick_entry")):
        name = f"Item-{fieldname or 'main'}-{prop}"
        if frappe.db.get_value("Property Setter", name, "value") != "0":
            make_property_setter(
                "Item",
                fieldname,
                prop,
                0,
                "Check",
                for_doctype=fieldname is None,
                validate_fields_for_doctype=False,
            )


def import_types(path):
    """Load approved types from a JSON file using bench execute."""
    with Path(path).open(encoding="utf-8") as source:
        records = json.load(source)
    if not isinstance(records, list):
        frappe.throw("The coding type file must contain a JSON array.")

    counts = {"created": 0, "configured": 0, "existing": 0}
    seen = set()
    for record in records:
        doc = frappe.get_doc(
            {
                "doctype": TYPE_DOCTYPE,
                "type_title": record["type_title"],
                "family_code": record["family_code"],
                "subfamily_code": record["subfamily_code"],
                "item_group": record["item_group"],
                "specifications": record.get("specifications", []),
            }
        )
        prefix = get_prefix(doc.family_code, doc.subfamily_code)
        if prefix in seen:
            frappe.throw(f"Prefix {prefix} appears more than once in the file.")
        seen.add(prefix)
        if frappe.db.exists(TYPE_DOCTYPE, prefix):
            existing = frappe.get_doc(TYPE_DOCTYPE, prefix)
            if (
                existing.item_group == doc.item_group
                and not existing.specifications
                and not frappe.db.exists("Item", {TYPE_FIELD: prefix})
                and doc.specifications
            ):
                existing.type_title = doc.type_title
                existing.set("specifications", get_specifications(doc))
                existing.save()
                counts["configured"] += 1
                continue
            if (
                existing.type_title != doc.type_title
                or existing.item_group != doc.item_group
                or get_specifications(existing) != get_specifications(doc)
            ):
                frappe.throw(f"Prefix {prefix} already exists with different settings. Review it in Desk.")
            counts["existing"] += 1
        else:
            doc.insert()
            counts["created"] += 1
    return counts
