"""Resolve voucher classifications without changing accounting records."""

import frappe
from frappe import _

SELECT_FIELDS = {
	"Payment Entry": "payment_type",
	"Journal Entry": "voucher_type",
	"Stock Entry": "stock_entry_type",
	"Asset Capitalization": "entry_type",
}
SPECIAL = {
	"Sales Invoice": {"Sales Invoice", "Credit Note", "Debit Note"},
	"Purchase Invoice": {"Purchase Invoice", "Debit Note"},
	"Purchase Receipt": {"Purchase Receipt", "Purchase Return"},
	"Delivery Note": {"Delivery Note", "Sales Return"},
}


def subtype_options(doctype):
	if not doctype or not frappe.db.exists("DocType", doctype):
		return []
	if doctype in SPECIAL:
		return sorted(SPECIAL[doctype])
	if field := SELECT_FIELDS.get(doctype):
		df = frappe.get_meta(doctype).get_field(field)
		if not df or df.fieldtype != "Select":
			return []
		return [value for value in (df.options or "").split("\n") if value]
	return [doctype] if frappe.get_meta(doctype).is_submittable else []


def validate_mapping(row):
	if not row.category or not row.category.strip() or row.category != row.category.strip():
		frappe.throw(_("Enter a category without leading or trailing spaces."))
	if row.voucher_subtype not in subtype_options(row.voucher_type):
		frappe.throw(_("Select a valid voucher subtype for {0}.").format(row.voucher_type))


def resolve_subtype(row, cache):
	key = (row.voucher_type, row.voucher_no)
	if key not in cache:
		if not all(key) or not frappe.db.exists(*key):
			frappe.throw(_("Cannot verify the source document for a voucher subtype."))
		doc = frappe.get_doc(*key)
		doc.check_permission("read")
		if not hasattr(doc, "get_voucher_subtype"):
			frappe.throw(_("Cannot verify the source document voucher subtype."))
		cache[key] = doc.get_voucher_subtype()
	return cache[key]
