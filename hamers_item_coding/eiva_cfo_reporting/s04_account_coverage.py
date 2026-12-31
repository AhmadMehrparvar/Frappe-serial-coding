"""Read-only account selection diagnostic for disposable financial templates."""

import json
from collections import Counter

import erpnext
import frappe
from frappe.utils import flt

from hamers_item_coding.eiva_cfo_reporting.desktop_trial_balance import _company_accounts, require_reporting
from hamers_item_coding.eiva_cfo_reporting.s02_native_profit import (
	UnsupportedNativeResult,
	require_disposable_site,
)
from hamers_item_coding.eiva_cfo_reporting.semantic_levels import AccountNode, account_path

SAFE_ACCOUNT_FIELDS = {
	"name",
	"parent_account",
	"root_type",
	"lft",
	"rgt",
	"account_type",
	"account_category",
	"account_number",
	"account_name",
	"company",
}


def inspect_coverage(company, template_name, fiscal_year, options=None, *, include_semantic_mapping=True):
	"""Inspect Balance Sheet account rows. This function is not whitelisted."""
	require_disposable_site()
	if company not in {"S00 Synthetic IRR", "_Test Company"}:
		raise UnsupportedNativeResult("Only isolated synthetic companies are supported")
	return _inspect_company_coverage(
		company, template_name, fiscal_year, options, include_semantic_mapping=include_semantic_mapping
	)


def _inspect_company_coverage(company, template_name, fiscal_year, options=None, *, include_semantic_mapping):
	from erpnext.accounts.doctype.financial_report_template.financial_report_engine import (
		DataCollector,
		FilterExpressionParser,
	)
	from erpnext.accounts.report.financial_statements import build_period_list

	if frappe.__version__ != "16.65.0" or erpnext.__version__ != "16.62.0":
		raise UnsupportedNativeResult("Unsupported native coverage version")
	if (
		not isinstance(template_name, str)
		or not template_name
		or not isinstance(fiscal_year, str)
		or not fiscal_year
	):
		raise UnsupportedNativeResult("Template and fiscal year are required")
	if options is None:
		options = {}
	if not isinstance(options, dict) or set(options) - {"finance_book", "include_default_book_entries"}:
		raise UnsupportedNativeResult("Unsupported coverage filters")
	book = options.get("finance_book")
	if book is not None and not isinstance(book, str):
		raise UnsupportedNativeResult("Invalid finance book")
	include_default = options.get("include_default_book_entries", 1)
	if include_default not in (0, 1, False, True):
		raise UnsupportedNativeResult("Invalid default finance-book setting")
	require_reporting("Eiva Semantic Balance Sheet", {"company": company})
	frappe.has_permission("Company", "read", company, throw=True)
	if include_semantic_mapping:
		frappe.has_permission("Eiva CFO Reporting Settings", "read", throw=True)
	frappe.has_permission("Financial Report Template", "read", template_name, throw=True)
	frappe.has_permission("Fiscal Year", "select", fiscal_year, throw=True)
	if book:
		frappe.has_permission("Finance Book", "select", book, throw=True)
	for doctype, fieldnames in {
		"Account": {"disabled", "lft", "rgt", "account_type", "account_category"},
		"Company": {"default_currency", "default_finance_book"},
		"Eiva CFO Reporting Settings": {"enabled", "account_levels"},
		"Eiva CFO Account Level": {"account", "account_level"},
		"Fiscal Year": {"year_start_date", "year_end_date", "disabled", "companies"},
		"Fiscal Year Company": {"company"},
		"Financial Report Template": {"rows", "report_type"},
		"Financial Report Row": {
			"reference_code",
			"display_name",
			"data_source",
			"calculation_formula",
			"balance_type",
			"hidden_calculation",
			"reverse_sign",
		},
	}.items():
		meta = frappe.get_meta(doctype)
		for fieldname in fieldnames:
			field = meta.get_field(fieldname)
			if field and (field.permlevel or field.get("mask")):
				raise UnsupportedNativeResult("Field-restricted coverage is unsupported")
	for doctype in ("Eiva CFO Account Level", "Fiscal Year Company", "Financial Report Row"):
		if frappe.get_hooks("has_permission").get(doctype):
			raise UnsupportedNativeResult("Custom child-row permissions are unsupported")
	template = frappe.get_doc("Financial Report Template", template_name)
	template.check_permission("read")
	if template.report_type != "Balance Sheet":
		raise UnsupportedNativeResult("Only Balance Sheet templates are supported")
	year = frappe.get_doc("Fiscal Year", fiscal_year)
	if (
		year.disabled
		or not year.year_start_date
		or not year.year_end_date
		or year.year_start_date > year.year_end_date
	):
		raise UnsupportedNativeResult("Invalid fiscal year")
	if year.companies and company not in {entry.company for entry in year.companies}:
		raise UnsupportedNativeResult("Fiscal year does not apply to the selected company")
	f = frappe._dict(
		company=company,
		from_fiscal_year=fiscal_year,
		to_fiscal_year=fiscal_year,
		period_start_date=str(year.year_start_date),
		period_end_date=str(year.year_end_date),
		filter_based_on="Date Range",
		periodicity="Yearly",
		selected_view="Report",
		accumulated_values=1,
		finance_book=book,
		include_default_book_entries=include_default,
	)
	periods = build_period_list(f)
	if len(periods or []) != 1:
		raise UnsupportedNativeResult("Expected one native fiscal-year period")
	f.period_start_date = periods[0].year_start_date
	if include_semantic_mapping:
		accounts, _, currency = _company_accounts(company)
	else:
		# Coverage of native Account Data does not use Eiva semantic levels.
		# Keep ancestry checks, without reading the settings document.
		records = frappe.get_list(
			"Account",
			filters={"company": company},
			fields=["name", "parent_account", "is_group"],
			page_length=0,
		)
		accounts = {r.name: AccountNode(r.parent_account, bool(r.is_group)) for r in records}
		currency = frappe.get_cached_value("Company", company, "default_currency")
	closing = _native_balances(company, f, periods)
	posting = frappe.get_list(
		"Account",
		filters={"company": company, "is_group": 0, "root_type": ["in", ["Asset", "Liability", "Equity"]]},
		fields=["name", "account_name", "account_number", "disabled", "root_type"],
		page_length=0,
	)
	index = {account.name: [] for account in posting}
	ambiguous_rows = []
	references = Counter(row.reference_code for row in template.rows if row.reference_code)
	parser = FilterExpressionParser()
	for row in template.rows:
		if row.data_source == "Custom API":
			ambiguous_rows.append({"row": row.idx, "reason": "custom_api_not_inspectable"})
			continue
		if row.data_source != "Account Data":
			if row.data_source not in {"Calculated Amount", "Blank Line", "Column Break", "Section Break"}:
				ambiguous_rows.append({"row": row.idx, "reason": "unknown_row_type"})
			continue
		row_info = {
			"index": row.idx,
			"reference": row.reference_code,
			"name": row.display_name,
			"hidden": bool(row.hidden_calculation),
			"balance_type": row.balance_type,
			"reverse_sign": bool(row.reverse_sign),
		}
		if not row.reference_code or references[row.reference_code] != 1 or not row.calculation_formula:
			ambiguous_rows.append({"row": row.idx, "reason": "missing_or_duplicate_reference_or_filter"})
			continue
		try:
			fields = _filter_fields(json.loads(row.calculation_formula))
			if not fields <= SAFE_ACCOUNT_FIELDS:
				raise ValueError("Unsupported account filter field")
			meta = frappe.get_meta("Account")
			for fieldname in fields:
				field = meta.get_field(fieldname)
				if field and (field.permlevel or field.get("mask")):
					raise ValueError("Restricted account filter field")
			condition = parser.build_condition(row, frappe.qb.DocType("Account"), raise_on_invalid=True)
			if condition is None:
				raise ValueError("Invalid native condition")
		except (ValueError, TypeError, frappe.ValidationError):
			ambiguous_rows.append({"row": row.idx, "reason": "invalid_or_uninterpretable_account_filter"})
			continue
		selected = DataCollector._parse_account_filter(company, row)
		for selected_account in selected:
			if selected_account.name in index:
				index[selected_account.name].append(row_info)
	results = []
	for account in posting:
		selected = index[account.name]
		reasons = []
		if ambiguous_rows:
			reasons.append("unresolved_template_rows")
		if account.disabled:
			reasons.append("disabled_account")
		if any(row["balance_type"] != "Closing Balance" for row in selected):
			reasons.append("non_closing_account_row")
		status = (
			"ambiguous"
			if reasons
			else "uncovered"
			if not selected
			else "covered_once"
			if len(selected) == 1
			else "overlap"
		)
		try:
			path = account_path(accounts, account.name)
			levels = [accounts[name].level for name in path if accounts[name].level is not None]
			semantic = (
				"not_evaluated"
				if not include_semantic_mapping
				else "missing"
				if not levels
				else "ambiguous"
				if len(set(levels)) != len(levels)
				else "mapped"
			)
		except (KeyError, ValueError):
			semantic = "ambiguous"
			status = "ambiguous"
			reasons.append("invalid_account_ancestry")
		amount = closing.get(account.name)
		if amount is None:
			raise UnsupportedNativeResult("Native account balance is missing")
		results.append(
			{
				"account": account.name,
				"account_name": account.account_name,
				"account_number": account.account_number,
				"company": company,
				"root_type": account.root_type,
				"currency": currency,
				"status": status,
				"ambiguity_reasons": reasons,
				"semantic_mapping": semantic,
				"financial_total_inclusion": "not_verified",
				"rows": selected,
				"closing_debit_minus_credit": flt(amount, 3),
				"native_balance_sheet_amount": flt(amount if account.root_type == "Asset" else -amount, 3),
			}
		)
	return {
		"company": company,
		"template": template_name,
		"fiscal_year": fiscal_year,
		"start_date": str(year.year_start_date),
		"as_of_date": str(year.year_end_date),
		"accounts": results,
		"ambiguous_rows": ambiguous_rows,
		"assurance": "account_selection_only",
		"scope_note": "Account Data selection only; calculated formulas and custom APIs require separate financial review.",
	}


def _filter_fields(expression):
	if isinstance(expression, list) and len(expression) == 3 and isinstance(expression[0], str):
		if expression[2] is None:
			raise ValueError("Null filter operands are unsupported")
		return {expression[0]}
	if isinstance(expression, dict) and len(expression) == 1:
		operator, children = next(iter(expression.items()))
		if operator in {"and", "or"} and isinstance(children, list) and children:
			return set().union(*(_filter_fields(child) for child in children))
	raise ValueError("Invalid filter structure")


def _native_balances(company, filters, periods):
	from erpnext.accounts.report import financial_statements as native

	balances = {}
	for root_type in ("Asset", "Liability", "Equity"):
		accounts = native.get_accounts(company, root_type)
		if not accounts:
			continue
		accounts, by_name, _ = native.filter_accounts(accounts)
		entries = {}
		roots = frappe.get_all(
			"Account", filters={"root_type": root_type}, fields=["parent_account", "lft", "rgt"]
		)
		for root in roots:
			if not root.parent_account:
				native.set_gl_entries_by_account(
					company,
					None,
					periods[-1].to_date,
					filters,
					entries,
					root.lft,
					root.rgt,
					root_type=root_type,
					ignore_closing_entries=False,
				)
		native.calculate_values(by_name, entries, periods, True, False)
		for account in accounts:
			if not account.is_group:
				balances[account.name] = account.get(periods[0].key, 0.0)
	return balances
