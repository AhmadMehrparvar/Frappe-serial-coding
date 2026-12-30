"""Disposable S06 view inside the existing Eiva Balance Sheet report."""

import math
from decimal import Decimal, InvalidOperation

import frappe
from frappe import _

from hamers_item_coding.eiva_cfo_reporting.s06_two_sided import execute_prototype
from hamers_item_coding.eiva_cfo_reporting.s07_output import output_data
from hamers_item_coding.eiva_cfo_reporting.s07_preview import (
	COMPANY,
	REFERENCES,
	TEMPLATE,
	require_preview_access,
)

ALLOWED = {
	"balance_sheet_view",
	"company",
	"comparison_year_1",
	"comparison_year_2",
	"comparison_year_3",
	"finance_book",
	"include_default_book_entries",
}


def execute_two_sided(filters):
	"""Use independently checked S06 results, rejecting unsupported scope."""
	require_preview_access()
	if set(filters) - ALLOWED:
		frappe.throw(
			_("فیلترهای انتخاب‌شده برای نمای دوطرفه پشتیبانی نمی‌شوند / Unsupported two-sided filters")
		)
	if filters.get("company") != COMPANY:
		frappe.throw(_("این نمای آزمایشی فقط برای شرکت مصنوعی مجاز است / Synthetic company only"))
	years = [filters.get(f"comparison_year_{n}") for n in (1, 2, 3)]
	if not years[0] or (years[2] and not years[1]) or any(y and not isinstance(y, str) for y in years):
		frappe.throw(
			_("سال‌های مالی متوالی را به ترتیب انتخاب کنید / Select consecutive fiscal years in order")
		)
	years = [year for year in years if year]
	book = filters.get("finance_book") or ""
	default_book = filters.get("include_default_book_entries", 0)
	if not isinstance(book, str) or default_book not in (0, 1, False, True, "0", "1"):
		frappe.throw(_("فیلتر دفتر مالی نامعتبر است / Invalid finance-book filter"))
	if book and not frappe.db.exists("Finance Book", book):
		frappe.throw(_("دفتر مالی معتبر نیست / Invalid finance book"))
	result = execute_prototype(
		COMPANY,
		TEMPLATE,
		years,
		REFERENCES,
		{
			"finance_book": book or None,
			"include_default_book_entries": int(default_book),
		},
	)
	data = output_data(result)
	columns = [{"fieldname": "asset_label", "label": _("Assets"), "fieldtype": "Data", "width": 210}]
	for i, y in enumerate(result["years"]):
		columns.append(
			{
				"fieldname": f"asset_{i}",
				"label": _("Fiscal Year") + " " + y["fiscal_year"],
				"fieldtype": "Currency",
				"options": f"currency_{i}",
				"width": 125,
			}
		)
	columns.append(
		{"fieldname": "credit_label", "label": _("Equity and Liabilities"), "fieldtype": "Data", "width": 240}
	)
	for i, y in enumerate(result["years"]):
		columns.append(
			{
				"fieldname": f"credit_{i}",
				"label": _("Fiscal Year") + " " + y["fiscal_year"],
				"fieldtype": "Currency",
				"options": f"currency_{i}",
				"width": 125,
			}
		)
	for i in range(len(years)):
		columns.append(
			{"fieldname": f"currency_{i}", "label": _("Currency"), "fieldtype": "Data", "hidden": 1}
		)
	rows = [
		{"asset_label": "UNAPPROVED / تأییدنشده", "credit_label": "TEST ONLY / فقط آزمایشی"},
		{"asset_label": "Semantic levels / سطوح حساب", "credit_label": "NOT EVALUATED / ارزیابی‌نشده"},
		{
			"asset_label": "Current/non-current / جاری و غیرجاری",
			"credit_label": "NOT EVALUATED / ارزیابی‌نشده",
		},
	]
	for y in result["years"]:
		rows.append(
			{
				"asset_label": f"Fiscal Year: {y['fiscal_year']} {y['start_date']}–{y['as_of_date']} {y['native']['currency']}",
				"credit_label": "Selection: {}; S05: {}; integrated: {}; profit: {}; numeric preview: {}".format(
					y["selection_coverage"]["status"],
					y["formula_inclusion"]["status"],
					y["formula_inclusion"].get("integrated_status", "NOT VERIFIED"),
					y["native_profit_semantics"]["status"],
					y["overall_readiness"],
				),
			}
		)
	for row in rows:
		for i, year in enumerate(result["years"]):
			row[f"asset_{i}"] = None
			row[f"credit_{i}"] = None
			row[f"currency_{i}"] = year["native"]["currency"]
	n = len(years)
	for source in data["rows"]:
		row = {"asset_label": source[0], "credit_label": source[n + 1]}
		for i, year in enumerate(result["years"]):
			row[f"asset_{i}"] = _report_number(source[i + 1])
			row[f"credit_{i}"] = _report_number(source[n + 2 + i])
			row[f"currency_{i}"] = year["native"]["currency"]
		rows.append(row)
	difference = {"asset_label": _("Difference"), "credit_label": ""}
	for i, year in enumerate(result["years"]):
		difference[f"asset_{i}"] = _report_number(year["prototype"]["reconciliation_difference"])
		difference[f"credit_{i}"] = None
		difference[f"currency_{i}"] = year["native"]["currency"]
	rows.insert(len(rows) - 1, difference)
	summary = []
	for y in result["years"]:
		summary.append(
			"{} ({}–{}, {}): selection {}, S05 formula {}, integrated formula {}, profit {}, numeric preview {}, difference {}".format(
				y["fiscal_year"],
				y["start_date"],
				y["as_of_date"],
				y["native"]["currency"],
				y["selection_coverage"]["status"],
				y["formula_inclusion"]["status"],
				y["formula_inclusion"].get("integrated_status", "NOT VERIFIED"),
				y["native_profit_semantics"]["status"],
				y["overall_readiness"],
				y["prototype"]["reconciliation_difference"],
			)
		)
	message = _(
		"پیش‌نمایش آزمایشی تأییدنشده؛ نگاشت سطوح حساب ارزیابی نشده و تفکیک جاری و غیرجاری موجود نیست. / UNAPPROVED preview; references A, L, E, NP, UP, GTA and GTL are experimental. Retained earnings is not separately identified. Semantic levels and current/non-current classification are not evaluated."
	)
	return (
		columns,
		rows,
		message + "<br>" + "<br>".join(frappe.utils.escape_html(s) for s in summary),
		None,
		None,
		True,
	)


def _report_number(value):
	"""Give Frappe numeric cells without silently losing decimal precision."""
	if value is None:
		return None
	try:
		decimal_value = Decimal(str(value))
		result = float(decimal_value)
		if (
			not math.isfinite(result)
			or len(decimal_value.normalize().as_tuple().digits) > 15
			or Decimal(str(result)) != decimal_value
		):
			raise ValueError("unsafe numeric conversion")
	except (ValueError, TypeError, InvalidOperation, OverflowError):
		frappe.throw(_("مبلغ قابل نمایش دقیق نیست / Amount cannot be represented safely"))
	return result
