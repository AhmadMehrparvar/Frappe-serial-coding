"""Server-rendered print preview for the isolated S07 page."""

import frappe
from frappe import _

from hamers_item_coding.eiva_cfo_reporting.s07_output import output_data
from hamers_item_coding.eiva_cfo_reporting.s07_preview import run_preview


def get_context(context):
	frappe.has_permission("GL Entry", "print", throw=True)
	params = frappe.form_dict
	value = params.get("include_default_book_entries", "1")
	if value not in (0, 1, "0", "1"):
		frappe.throw(_("Invalid checkbox value"))
	result = run_preview(params.get("fiscal_years", ""), params.get("finance_book", ""), int(value))
	context.update(output_data(result))
	context.no_cache = 1
	context.title = "Unapproved print preview"
