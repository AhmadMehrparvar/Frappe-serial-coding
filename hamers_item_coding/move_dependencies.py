"""Find operational dependencies and serialize ordinary Link writers with a move."""

import frappe
from frappe import _
from frappe.model.dynamic_links import get_dynamic_links, invalidate_distinct_link_doctypes
from frappe.model.rename_doc import get_link_fields

from hamers_item_coding.series import CODE

MOVE_DOCTYPE = "HPI Item Move"
# These records contain administrative references which native rename updates.
LIVE_LINKS = {
    (MOVE_DOCTYPE, "item"),
    ("File", "attached_to_name"),
    ("Comment", "reference_name"),
}
# ERPNext stores the Pricing Rule's conditional items as plain Data.
TEXT_LINKS = {("Pricing Rule Detail", "item_code")}


def lock_referenced_items(doc, method=None):
    names = set()
    for row in (doc, *doc.get_all_children()):
        for field in row.meta.get_link_fields():
            if field.options == "Item":
                names.add(row.get(field.fieldname))
        for field in row.meta.get_dynamic_link_fields():
            if row.get(field.options) == "Item":
                names.add(row.get(field.fieldname))
        for doctype, field in TEXT_LINKS:
            if row.doctype == doctype:
                names.add(row.get(field))

    for name in sorted(name for name in names if isinstance(name, str) and CODE.fullmatch(name)):
        if not frappe.db.get_value("Item", name, "name", for_update=True):
            if frappe.db.table_exists(MOVE_DOCTYPE) and frappe.db.get_value(
                MOVE_DOCTYPE, {"old_code": name}, "name", for_update=True
            ):
                frappe.throw(_("This document uses an Item Code that has moved. Reload and select the current Item."),
                             frappe.LinkValidationError)


def inspect_dependencies(item, lock=False):
    if item.is_stock_item or item.has_serial_no or item.has_batch_no or item.is_fixed_asset:
        frappe.throw(_("Only non-stock Items without serial, batch, or asset tracking can be moved."))
    if item.variant_of or item.has_variants:
        frappe.throw(_("Templates and variants require a separate migration."))
    if item.barcodes or item.supplier_items or item.customer_items:
        frappe.throw(_("Review and resolve barcode, supplier, and customer code mappings before moving this Item."))

    found = set()
    for link in get_link_fields("Item"):
        dt, field = link.parent, link.fieldname
        meta = frappe.get_meta(dt)
        if meta.issingle:
            if frappe.db.get_singles_dict(dt, for_update=lock).get(field) == item.name:
                found.add((dt, field))
            continue
        if frappe.db.get_value(dt, {field: item.name}, "name", for_update=lock, order_by=None):
            found.add((dt, field))

    for link in get_dynamic_links():
        dt, field = link.parent, link.fieldname
        meta = frappe.get_meta(dt)
        if meta.is_virtual or not meta.get_field(field) or meta.get_field(field).is_virtual:
            continue
        options = meta.get_field(field).options
        if meta.issingle:
            values = frappe.db.get_singles_dict(dt, for_update=lock)
            exists = values.get(options) == "Item" and values.get(field) == item.name
        else:
            exists = frappe.db.get_value(
                dt, {options: "Item", field: item.name}, "name", for_update=lock, order_by=None
            )
        if exists:
            found.add((dt, field))
            if lock and (dt, field) in LIVE_LINKS:
                invalidate_distinct_link_doctypes(dt, options, "Item")

    for dt, field in TEXT_LINKS:
        if frappe.db.get_value(dt, {field: item.name}, "name", for_update=lock, order_by=None):
            found.add((dt, field))

    blocked = sorted({dt for dt, field in found - LIVE_LINKS})
    if blocked:
        frappe.throw(_("This Item has unsupported dependencies in {0}. Review them before requesting a move.").format(
            ", ".join(_(dt) for dt in blocked)
        ))
    return sorted({dt for dt, field in found})


def verify_live_links(old_code):
    for dt, field, filters in (
        (MOVE_DOCTYPE, "item", {}),
        ("File", "attached_to_name", {"attached_to_doctype": "Item"}),
        ("Comment", "reference_name", {"reference_doctype": "Item"}),
    ):
        if frappe.db.get_value(dt, {**filters, field: old_code}, "name", for_update=True, order_by=None):
            frappe.throw(_("A live {0} reference still uses the old Item Code. The move was cancelled.").format(_(dt)))
