"""Explicitly reconcile a Variant specification after an operator reviews it."""

import frappe
from frappe import _

from hamers_item_coding.setup import TYPE_FIELD, VALUES_FIELD
from hamers_item_coding.specifications import TYPE_DOCTYPE, canonical_value, validate_value


@frappe.whitelist(methods=["POST"])
def resolve(item_code: str, specification_key: str, native_attribute: str,
            expected_value: str, expected_native_value: str, reason: str) -> dict:
    frappe.only_for("System Manager")
    if not all(isinstance(value, str) for value in (
        item_code, specification_key, native_attribute, expected_value, expected_native_value, reason
    )) or not reason.strip() or len(reason) > 1000:
        frappe.throw(_("Provide the reviewed values and a reason."))
    type_name = frappe.db.get_value("Item", item_code, TYPE_FIELD)
    if not type_name:
        frappe.throw(_("Select a coded Item Variant."))
    coding_type = frappe.get_doc(TYPE_DOCTYPE, type_name, for_update=True)
    coding_type.check_permission("read")
    item = frappe.get_doc("Item", item_code, for_update=True)
    item.check_permission("write")
    if not item.variant_of:
        frappe.throw(_("Select a saved Item Variant."))
    if item.get(TYPE_FIELD) != type_name:
        frappe.throw(_("The coding type changed. Refresh and review again."))
    definitions = [row for row in coding_type.specifications if row.attribute_key == specification_key and not row.retired]
    rows = [row for row in item.get(VALUES_FIELD) if row.attribute_key == specification_key and not row.retired]
    attributes = [row for row in item.attributes if row.attribute == native_attribute]
    if len(definitions) != 1 or len(rows) != 1 or len(attributes) != 1:
        frappe.throw(_("The specification or native attribute is unavailable. Refresh and review again."))
    definition, row, attribute = definitions[0], rows[0], attributes[0]
    if definition.native_attribute and definition.native_attribute != native_attribute:
        frappe.throw(_("The configured native attribute changed. Refresh and review again."))
    current, native = row.attribute_value or "", attribute.attribute_value or ""
    if current != expected_value or native != expected_native_value or not native:
        frappe.throw(_("The values changed or the native value is empty. Refresh and review again."))
    native = validate_value(definition.as_dict(), native)
    if canonical_value(row.value_kind, current) == canonical_value(row.value_kind, native):
        frappe.throw(_("The values already agree."))
    row.attribute_value = native
    item.save()
    item.add_comment("Comment", _("Variant specification {0} reconciled from {1} to {2} using {3}. Reason: {4}").format(
        frappe.utils.escape_html(specification_key), frappe.utils.escape_html(current),
        frappe.utils.escape_html(native), frappe.utils.escape_html(native_attribute), frappe.utils.escape_html(reason.strip())
    ))
    return {"item": item.name, "specification_key": specification_key, "value": native}
