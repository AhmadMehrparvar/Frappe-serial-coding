"""Read-only S07 preview, restricted to the explicitly identified disposable worker."""

import json

import frappe
from frappe import _

from hamers_item_coding.eiva_cfo_reporting.desktop_trial_balance import require_reporting
from hamers_item_coding.eiva_cfo_reporting.s02_native_profit import (
	UnsupportedNativeResult,
	require_disposable_site,
)
from hamers_item_coding.eiva_cfo_reporting.s06_two_sided import execute_prototype

COMPANY = "S00 Synthetic IRR"
TEMPLATE = "S07 UNAPPROVED Preview"
REFERENCES = {
	"asset": "A",
	"liability": "L",
	"equity": "E",
	"current_profit": "NP",
	"unclosed_profit": "UP",
	"asset_total": "GTA",
	"credit_total": "GTL",
}


def require_preview_access():
	"""Apply the same report and full-ledger checks as S06 before any disclosure."""
	require_disposable_site()
	if frappe.local.site != "hamers.localhost" or str(frappe.conf.db_port) != "13317":
		raise UnsupportedNativeResult("Preview only available on the confirmed isolated worker")
	require_reporting("Eiva Semantic Balance Sheet", {"company": COMPANY})
	frappe.has_permission("Financial Report Template", "read", TEMPLATE, throw=True)


@frappe.whitelist(methods=["GET"])
def preview(fiscal_years: str, finance_book: str = "", include_default_book_entries: int = 1):
	"""Return validated annual S06 results, without enabling a public report."""
	return run_preview(fiscal_years, finance_book, include_default_book_entries)


def run_preview(fiscal_years, finance_book, include_default_book_entries, extra_fields=()):
	"""Validate the request and run the same protected calculation for every output."""
	require_preview_access()
	unknown = set(frappe.form_dict or {}) - {
		"cmd",
		"fiscal_years",
		"finance_book",
		"include_default_book_entries",
		"_",
		*extra_fields,
	}
	if unknown:
		frappe.throw(_("این فیلترها در پیش‌نمایش پشتیبانی نمی‌شوند / Unsupported filters"))
	try:
		years = json.loads(fiscal_years)
	except (TypeError, ValueError):
		frappe.throw(_("سال‌های مالی معتبر انتخاب کنید / Invalid fiscal years"))
	if not isinstance(years, list) or not 1 <= len(years) <= 3:
		frappe.throw(_("یک تا سه سال مالی متوالی انتخاب کنید / Select one to three consecutive years"))
	if not isinstance(finance_book, str) or include_default_book_entries not in (0, 1):
		frappe.throw(_("فیلتر نامعتبر است / Invalid filter"))
	if finance_book and not frappe.db.exists("Finance Book", finance_book):
		frappe.throw(_("دفتر مالی معتبر نیست / Invalid finance book"))
	result = execute_prototype(
		COMPANY,
		TEMPLATE,
		years,
		REFERENCES,
		{
			"finance_book": finance_book or None,
			"include_default_book_entries": include_default_book_entries,
		},
	)
	# Account-level diagnostics can contain sensitive identifiers; only the
	# already-authorized summary and native-formatted result are returned.
	for year in result["years"]:
		year.pop("accounts", None)
	result["finance_book"] = finance_book
	return result


def create_disposable_template():
	"""Create the explicit experimental template on the marked worker only."""
	require_disposable_site()
	if frappe.local.site != "hamers.localhost" or str(frappe.conf.db_port) != "13317":
		raise UnsupportedNativeResult("Wrong site")
	if frappe.session.user != "Administrator":
		frappe.throw(_("Administrator required"), frappe.PermissionError)
	if frappe.db.exists("Financial Report Template", TEMPLATE):
		raise UnsupportedNativeResult("Preview template already exists; inspect it before reuse")

	def account(ref, root, reverse=0):
		return {
			"reference_code": ref,
			"display_name": ref,
			"data_source": "Account Data",
			"calculation_formula": json.dumps(["root_type", "=", root]),
			"balance_type": "Closing Balance",
			"reverse_sign": reverse,
		}

	def calc(ref, formula):
		return {
			"reference_code": ref,
			"display_name": ref,
			"data_source": "Calculated Amount",
			"calculation_formula": formula,
		}

	frappe.get_doc(
		{
			"doctype": "Financial Report Template",
			"template_name": TEMPLATE,
			"report_type": "Balance Sheet",
			"rows": [
				account("A", "Asset"),
				{"data_source": "Column Break", "display_name": "Equity and liabilities"},
				account("E", "Equity", 1),
				account("L", "Liability", 1),
				calc("NP", "0"),
				calc("UP", "0"),
				{"data_source": "Section Break"},
				calc("GTA", "A"),
				{"data_source": "Column Break"},
				calc("GTL", "L+E+NP+UP"),
			],
		}
	).insert()
