"""Two-sided views inside the existing Eiva Balance Sheet report."""

import math
from decimal import Decimal, InvalidOperation

import frappe
from frappe import _

from hamers_item_coding.eiva_cfo_reporting.desktop_trial_balance import require_reporting
from hamers_item_coding.eiva_cfo_reporting.retained_earnings import ACCOUNT_FIELD, ACCOUNT_ROW
from hamers_item_coding.eiva_cfo_reporting.s02_native_profit import UnsupportedNativeResult
from hamers_item_coding.eiva_cfo_reporting.s06_two_sided import (
	ROLES,
	SECTIONS,
	_execute_template,
	execute_prototype,
)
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
PROFILE = "Eiva CFO Balance Sheet Profile"
PROFILE_FIELDS = ["name", "enabled", "report_template", "template_digest", *sorted(ROLES | SECTIONS.keys())]


def execute_two_sided(filters):
	"""Use independently checked S06 results, rejecting unsupported scope."""
	configured = filters.get("balance_sheet_view") == "company_two_sided"
	if configured:
		require_reporting("Eiva Semantic Balance Sheet", filters)
		frappe.has_permission("Company", "read", filters["company"], throw=True)
	else:
		require_preview_access()
	if set(filters) - ALLOWED:
		frappe.throw(
			_("فیلترهای انتخاب‌شده برای نمای دوطرفه پشتیبانی نمی‌شوند / Unsupported two-sided filters")
		)
	if not configured and filters.get("company") != COMPANY:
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
	options = {"finance_book": book or None, "include_default_book_entries": int(default_book)}
	if configured:
		result = _company_result(filters["company"], years, options)
		display_rows = _company_rows(result["years"])
	else:
		result = execute_prototype(COMPANY, TEMPLATE, years, REFERENCES, options)
		display_rows = output_data(result)["rows"]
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
	if configured:
		rows = [
			{
				"asset_label": _("Configured company view"),
				"credit_label": _("Reconciled with native ERPNext"),
			},
			{"asset_label": _("Semantic levels"), "credit_label": _("Not evaluated")},
		]
	for y in result["years"]:
		if configured:
			rows.append(
				{
					"asset_label": _("{0}: {1} to {2} ({3})").format(
						y["fiscal_year"], y["start_date"], y["as_of_date"], y["native"]["currency"]
					),
					"credit_label": _(
						"Account coverage, formula inclusion and profit reconciliation passed."
					),
				}
			)
			continue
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
	for source in display_rows:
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
	if configured:
		message = _(
			"Account sections follow the reviewed company template. Semantic account levels are not evaluated. Retained earnings, when mapped, are included in equity."
		)
	return (
		columns,
		rows,
		message + "<br>" + "<br>".join(frappe.utils.escape_html(s) for s in summary),
		None,
		None,
		True,
	)


def _company_result(company, years, options):
	# Read only the allowlisted profile fields after checking the company and full ledger scope.
	profile = frappe.db.get_value(PROFILE, {"company": company}, PROFILE_FIELDS, as_dict=True)
	if not profile or not profile.enabled or not profile.template_digest:
		frappe.throw(_("Enable a reviewed two-sided Balance Sheet profile for this company first."))
	refs = {role: profile[role] for role in ROLES | SECTIONS.keys()}
	accounts = _retained_accounts(profile.name)
	try:
		result = _execute_template(
			company,
			profile.report_template,
			years,
			refs,
			options,
			expected_snapshot=profile.template_digest,
			retained_accounts=accounts,
		)
	except UnsupportedNativeResult as exc:
		frappe.throw(frappe.utils.escape_html(str(exc)))
	if (
		frappe.db.get_value(PROFILE, {"company": company}, PROFILE_FIELDS, as_dict=True) != profile
		or _retained_accounts(profile.name) != accounts
	):
		frappe.throw(_("The Balance Sheet profile changed. Run the report again."))
	return result


def _retained_accounts(profile_name):
	# The report has already checked the selected company and full ledger scope.
	return tuple(
		frappe.get_all(
			ACCOUNT_ROW,
			filters={"parent": profile_name, "parenttype": PROFILE, "parentfield": ACCOUNT_FIELD},
			pluck="account",
			order_by="idx asc, name asc",
		)
	)


def _company_rows(years):
	retained_label = (
		_("Retained earnings (included in equity)")
		if years[0]["prototype"]["retained_earnings"] is not None
		else _("Retained earnings (not separately identified)")
	)
	sections = [
		((_("Non-current assets"), "noncurrent_asset"), (_("Equity"), "equity")),
		(None, (retained_label, "retained_earnings")),
		((_("Current assets"), "current_asset"), (_("Non-current liabilities"), "noncurrent_liability")),
		((_("Assets subtotal"), "asset"), (_("Current liabilities"), "current_liability")),
		(None, (_("Total liabilities"), "liability")),
		(None, (_("Current-year profit or loss"), "current_profit")),
		(None, (_("Unclosed prior-year profit or loss"), "unclosed_profit")),
		((_("Total assets"), "asset_total"), (_("Total equity and liabilities"), "credit_total")),
	]
	return [
		[
			value
			for section in pair
			for value in (
				[section[0], *(year["prototype"][section[1]] for year in years)]
				if section
				else ["", *([None] * len(years))]
			)
		]
		for pair in sections
	]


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
