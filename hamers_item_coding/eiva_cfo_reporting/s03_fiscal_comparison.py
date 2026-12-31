"""Independent fiscal-year comparisons for the disposable S00 prototype only."""

from datetime import timedelta

import frappe

from hamers_item_coding.eiva_cfo_reporting.desktop_trial_balance import require_reporting
from hamers_item_coding.eiva_cfo_reporting.s02_native_profit import (
	UnsupportedNativeResult,
	_execute_native,
	execute_isolated,
	require_disposable_site,
)


def compare_fiscal_years(company, fiscal_years, options=None):
	"""Compare complete consecutive years, each calculated by the native report."""
	require_disposable_site()
	if company != "S00 Synthetic IRR":
		raise UnsupportedNativeResult("Only the isolated S00 fixture is supported")
	return _compare_company_years(company, fiscal_years, options, run_native=execute_isolated)


def _compare_company_years(company, fiscal_years, options=None, *, run_native=_execute_native):
	if not isinstance(fiscal_years, (list, tuple)) or not fiscal_years:
		raise UnsupportedNativeResult("Select fiscal years")
	if any(not isinstance(y, str) or not y for y in fiscal_years) or len(set(fiscal_years)) != len(
		fiscal_years
	):
		raise UnsupportedNativeResult("Invalid or duplicated fiscal years")
	if options is None:
		options = {}
	if not isinstance(options, dict) or set(options) - {"finance_book", "include_default_book_entries"}:
		raise UnsupportedNativeResult("Unsupported comparison filters")
	require_reporting("Eiva Semantic Balance Sheet", {"company": company})
	years = []
	for name in fiscal_years:
		frappe.has_permission("Fiscal Year", "select", name, throw=True)
		if not frappe.db.exists("Fiscal Year", name):
			raise UnsupportedNativeResult(f"Fiscal year not found: {name}")
		year = frappe.get_doc("Fiscal Year", name)
		if (
			year.disabled
			or not year.year_start_date
			or not year.year_end_date
			or year.year_start_date > year.year_end_date
		):
			raise UnsupportedNativeResult(f"Disabled or invalid fiscal year: {name}")
		companies = {row.company for row in year.companies}
		if companies and company not in companies:
			raise UnsupportedNativeResult(f"Fiscal year does not apply to company: {name}")
		years.append(year)
	years.sort(key=lambda y: y.year_start_date)
	for previous, current in zip(years, years[1:], strict=False):
		if previous.year_end_date + timedelta(days=1) != current.year_start_date:
			raise UnsupportedNativeResult("Fiscal years must be consecutive and non-overlapping")
	# Check overlapping active years, including years not selected by the caller.
	for year in years:
		conflicts = frappe.get_all(
			"Fiscal Year",
			filters={
				"disabled": 0,
				"name": ["!=", year.name],
				"year_start_date": ["<=", year.year_end_date],
				"year_end_date": [">=", year.year_start_date],
			},
			pluck="name",
		)
		for other in conflicts:
			assigned = frappe.get_all("Fiscal Year Company", filters={"parent": other}, pluck="company")
			if not assigned or company in assigned:
				raise UnsupportedNativeResult(f"Overlapping fiscal year: {other}")
	results = []
	for year in years:
		filters = {
			"company": company,
			"from_fiscal_year": year.name,
			"to_fiscal_year": year.name,
			"period_start_date": str(year.year_start_date),
			"period_end_date": str(year.year_end_date),
			"filter_based_on": "Date Range",
			"periodicity": "Yearly",
			"accumulated_values": 1,
			"selected_view": "Report",
			"finance_book": options.get("finance_book"),
			"include_default_book_entries": options.get("include_default_book_entries", 1),
		}
		parsed = run_native(filters)
		if len(parsed["periods"]) != 1:
			raise UnsupportedNativeResult(f"Expected one annual native period: {year.name}")
		key = parsed["periods"][0]
		results.append(
			{
				"fiscal_year": year.name,
				"start_date": str(year.year_start_date),
				"as_of_date": str(year.year_end_date),
				"currency": frappe.get_cached_value("Company", company, "default_currency"),
				"current_profit": parsed["current_profit"][key],
				"unclosed_profit": parsed["unclosed_profit"][key],
				"profit_row_status": parsed["profit_row_status"],
				"asset": parsed["asset"][key],
				"liability": parsed["liability"][key],
				"equity": parsed["equity"][key],
				"total": parsed["total"][key],
				"retained_earnings": {"status": "not_separately_identified"},
			}
		)
	return results
