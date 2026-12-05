import frappe
from frappe import _
from frappe.query_builder.functions import IfNull
from pypika.functions import Cast
from frappe.utils import flt, today

from erpnext.selling.doctype.party_specific_item.party_specific_item import get_allowed_items_condition
from erpnext.stock.doctype.company_restriction.company_restriction import get_restriction_criterion

from hamers_item_coding.setup import TYPE_FIELD, VALUES_FIELD
from hamers_item_coding.specifications import (
    TYPE_DOCTYPE,
    canonical_value,
    active_specifications,
    validate_value,
)

SEARCH_LIMIT = 50
ITEM_FILTERS = {
    "Material Request": {},
    "BOM": {"include_item_in_manufacturing": 1, "is_fixed_asset": 0},
    "Work Order": {"is_stock_item": 1},
}
MATERIAL_REQUEST_FILTERS = {
    "Purchase": {"is_purchase_item": 1},
    "Subcontracting": {"is_stock_item": 1, "is_sub_contracted_item": 1},
    "Manufacture": {"is_stock_item": 1, "include_item_in_manufacturing": 1},
}


@frappe.whitelist(methods=["POST"])
def find_items(
    coding_type: str,
    specs: str,
    target: str,
    company: str | None = None,
    warehouse: str | None = None,
    document_name: str | None = None,
    material_request_type: str | None = None,
    customer: str | None = None,
):
    if target not in ITEM_FILTERS:
        frappe.throw(_("Unsupported document for technical Item search."))
    if document_name:
        target_doc = frappe.get_doc(target, document_name)
        target_doc.check_permission("write")
        if target_doc.docstatus != 0:
            frappe.throw(_("Technical Item search is available on draft documents."))
    else:
        frappe.has_permission(target, ptype="create", throw=True)
    type_doc = frappe.get_doc(TYPE_DOCTYPE, coding_type)
    type_doc.check_permission("read")
    definitions = {row["attribute_key"]: row for row in active_specifications(type_doc)}

    terms = frappe.parse_json(specs)
    if not isinstance(terms, list) or len(terms) > len(definitions):
        frappe.throw(_("Select valid technical specifications to filter by."))
    filters_by_key = {}
    for term in terms:
        key = term.get("attribute_key") if isinstance(term, dict) else None
        if not isinstance(key, str) or key not in definitions or key in filters_by_key:
            frappe.throw(_("Use each configured technical specification at most once."))
        definition = definitions[key]
        value = validate_value(definition, term.get("value"), allow_missing=True)
        if not value:
            frappe.throw(_("Enter a value for each selected technical specification."))
        filters_by_key[key] = canonical_value(definition["value_kind"], value)

    filters = {TYPE_FIELD: coding_type, "disabled": 0, "has_variants": 0, **ITEM_FILTERS[target]}
    if target == "Material Request":
        filters.update(MATERIAL_REQUEST_FILTERS.get(material_request_type, {"is_stock_item": 1}))
    item_table = frappe.qb.DocType("Item")
    query = frappe.qb.get_query(
        "Item",
        filters=filters,
        fields=["name", "item_name", "stock_uom", "is_stock_item"],
        order_by="name",
        limit=SEARCH_LIMIT + 1,
        ignore_permissions=False,
    )
    query = query.where(IfNull(item_table.end_of_life, "3099-12-31") > today())
    specification = frappe.qb.DocType("HPI Item Specification Value")
    for key, value in filters_by_key.items():
        matches = (
            frappe.qb.from_(specification)
            .select(specification.parent)
            .where(
                (specification.parenttype == "Item")
                & (specification.parentfield == VALUES_FIELD)
                & (specification.attribute_key == key)
                & (specification.search_value == value)
            )
        )
        if frappe.db.db_type == "mariadb":
            # Use the normal comparison for the index and keep exact case/accents.
            matches = matches.where(Cast(specification.search_value, "BINARY") == Cast(value, "BINARY"))
        query = query.where(item_table.name.isin(matches))

    if company:
        query = query.where(get_restriction_criterion("Item", [company]))
    if target == "Material Request" and material_request_type == "Customer Provided" and customer:
        condition = get_allowed_items_condition("Customer", customer)
        if condition is not None:
            query = query.where(condition)
    items = query.run(as_dict=True)
    hits = items[:SEARCH_LIMIT]
    quantities = stock_quantities([item.name for item in hits], company, warehouse)
    for item in hits:
        item.on_hand = quantities.get(item.name, 0) if quantities is not None and item.is_stock_item else None
    return {"items": hits, "has_more": len(items) > SEARCH_LIMIT}


def stock_quantities(items, company, warehouse):
    if (
        not items
        or not company
        or not frappe.has_permission("Warehouse", "read")
        or not frappe.has_permission("Bin", "read")
    ):
        return None
    filters = {"company": company, "is_group": 0, "disabled": 0}
    if warehouse:
        filters["name"] = warehouse
    allowed = frappe.get_list("Warehouse", filters=filters, pluck="name", limit_page_length=0)
    if not allowed:
        return None
    bins = frappe.get_list(
        "Bin",
        filters={"item_code": ["in", items], "warehouse": ["in", allowed]},
        fields=["item_code", "actual_qty"],
        limit_page_length=0,
    )
    totals = {}
    for row in bins:
        totals[row.item_code] = totals.get(row.item_code, 0) + flt(row.actual_qty)
    return totals
