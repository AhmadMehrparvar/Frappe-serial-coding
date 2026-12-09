import json

import frappe
from frappe import _

from hamers_item_coding.setup import TYPE_FIELD, VALUES_FIELD
from hamers_item_coding.specifications import active_specifications, validate_value


@frappe.whitelist()
def create_variant(item, args, use_template_image=False):
    """Use the native attribute as the value for explicitly mapped Variant specs."""
    from erpnext.controllers.item_variant import create_variant as native_create_variant

    variant = native_create_variant(item, args, use_template_image)
    _derive_mapped_values(variant)
    return variant


@frappe.whitelist(methods=["POST"])
def enqueue_multiple_variant_creation(item, args, use_template_image=False):
    """Keep ERPNext's native entry point while deriving mapped values for each Variant."""
    frappe.has_permission("Item", ptype="create", throw=True)
    use_template_image = frappe.parse_json(use_template_image)
    variants = json.loads(args) if isinstance(args, str) else args
    variants = {key: values for key, values in variants.items() if values}
    if not variants:
        frappe.throw(_("Please select at least one attribute value"))

    total = 1
    for values in variants.values():
        total *= len(values)
    if total >= 600:
        frappe.throw(_("Please do not create more than 500 items at a time"))

    if total < 10:
        return create_multiple_variants(item, args, use_template_image)

    frappe.enqueue(
        "hamers_item_coding.variant_creation.create_multiple_variants",
        item=item,
        args=args,
        use_template_image=use_template_image,
        now=frappe.in_test,
    )
    return "queued"


def create_multiple_variants(item, args, use_template_image=False):
    """Create variants with ERPNext's duplicate checks and the mapped-value adapter."""
    from erpnext.controllers.item_variant import (
        generate_keyed_value_combinations,
        get_variant,
    )

    if isinstance(args, str):
        args = json.loads(args)
    args = {key: values for key, values in args.items() if values}
    template = frappe.get_doc("Item", item)
    count = 0
    for attribute_values in generate_keyed_value_combinations(args):
        if get_variant(item, args=attribute_values):
            continue
        variant = create_variant(item, attribute_values)
        if use_template_image and template.image:
            variant.image = template.image
        variant.save()
        count += 1
    return count


def _derive_mapped_values(variant):
    """Replace template-copied mapped values in native Variant creation output."""
    if not variant.variant_of:
        return
    type_name = variant.get(TYPE_FIELD) or frappe.db.get_value("Item", variant.variant_of, TYPE_FIELD)
    if not type_name:
        return
    definitions = active_specifications(frappe.get_doc("HPI Item Coding Type", type_name))
    native = {row.attribute: str(row.attribute_value or "").strip() for row in variant.attributes}
    rows = {row.attribute_key: row for row in variant.get(VALUES_FIELD)}

    for definition in definitions:
        attribute = definition.get("native_attribute")
        if not attribute or not native.get(attribute):
            continue
        value = validate_value(definition, native[attribute])
        row = rows.get(definition["attribute_key"])
        if row:
            row.attribute_value = value
        else:
            variant.append(VALUES_FIELD, {
                "attribute_key": definition["attribute_key"],
                "attribute_value": value,
            })
