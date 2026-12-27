"""Permission-checked options for Eiva financial reports."""

import frappe
from frappe import _
from frappe.desk.query_report import get_report_doc

from hamers_item_coding.eiva_cfo_reporting.voucher_subtypes import subtype_options

REPORTS = frozenset({"Eiva Semantic Trial Balance", "Eiva Account Ledgers", "Eiva Semantic Balance Sheet"})


@frappe.whitelist(methods=["GET"])
def voucher_categories(report: str) -> list[str]:
	if report not in REPORTS:
		frappe.throw(_("Invalid report"), frappe.PermissionError)
	get_report_doc(report)
	if not frappe.db.get_single_value("Eiva CFO Reporting Settings", "enabled"):
		frappe.throw(_("Eiva CFO Reporting is disabled on this site."), frappe.PermissionError)
	settings = frappe.get_single("Eiva CFO Reporting Settings")
	return sorted({row.category for row in settings.voucher_categories if row.category})


@frappe.whitelist(methods=["GET"])
def voucher_subtypes(voucher_type: str, report: str = "") -> list[str]:
	if report:
		if report not in REPORTS:
			frappe.throw(_("Invalid report"), frappe.PermissionError)
		get_report_doc(report)
	else:
		frappe.has_permission("Eiva CFO Reporting Settings", "write", throw=True)
	return subtype_options(voucher_type)
