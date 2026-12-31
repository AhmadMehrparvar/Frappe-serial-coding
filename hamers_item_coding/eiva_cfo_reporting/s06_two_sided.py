"""Disposable S06 native-template profit bridge; not whitelisted or public."""

import math
from collections import Counter, defaultdict
from decimal import Decimal, InvalidOperation

import frappe
from frappe.utils import rounded

from hamers_item_coding.eiva_cfo_reporting.retained_earnings import retained_earnings_balance
from hamers_item_coding.eiva_cfo_reporting.s02_native_profit import (
	UnsupportedNativeResult,
	require_disposable_site,
)
from hamers_item_coding.eiva_cfo_reporting.s03_fiscal_comparison import (
	_compare_company_years,
	compare_fiscal_years,
)
from hamers_item_coding.eiva_cfo_reporting.s05_formula_coverage import (
	UnsupportedFormula,
	_inspect_company_formula,
	_trace_target,
	inspect_formula_inclusion,
)
from hamers_item_coding.eiva_cfo_reporting.s07_currency_metadata import fix_segment_currency_columns

ROLES = {"asset", "liability", "equity", "current_profit", "unclosed_profit", "asset_total", "credit_total"}
SECTIONS = {
	"noncurrent_asset": "Asset",
	"current_asset": "Asset",
	"noncurrent_liability": "Liability",
	"current_liability": "Liability",
}


def execute_prototype(company, template_name, fiscal_years, references, options=None):
	"""Render independent annual native templates with explicit experimental references."""
	require_disposable_site()
	if frappe.local.site != "hamers.localhost" or str(frappe.conf.db_port) != "13317":
		raise UnsupportedNativeResult("Prototype requires the confirmed isolated worker site")
	return _execute_template(company, template_name, fiscal_years, references, options)


def _execute_template(
	company, template_name, fiscal_years, references, options, *, expected_snapshot=None, retained_accounts=()
):
	configured = expected_snapshot is not None
	if not isinstance(references, dict) or set(references) != (
		ROLES | SECTIONS.keys() if configured else ROLES
	):
		raise UnsupportedNativeResult("Explicit prototype row references are required")
	if any(not isinstance(value, str) or not value for value in references.values()) or len(
		set(references.values())
	) != len(references):
		raise UnsupportedNativeResult("Prototype references must be distinct nonempty strings")
	compare = _compare_company_years if configured else compare_fiscal_years
	inspect = _inspect_company_formula if configured else inspect_formula_inclusion
	baselines = compare(company, fiscal_years, options)
	frappe.has_permission("Financial Report Template", "read", template_name, throw=True)
	template = frappe.get_doc("Financial Report Template", template_name)
	template.check_permission("read")
	snapshot = _template_snapshot(template)
	if configured and _template_digest(template) != expected_snapshot:
		raise UnsupportedNativeResult("The configured template changed. Review and approve it again.")
	targets = {
		"Asset": {"reference": references["asset_total"], "native_total": "asset"},
		"Liability": {"reference": references["credit_total"], "native_total": "total"},
		"Equity": {"reference": references["credit_total"], "native_total": "total"},
	}
	out = []
	for native in baselines:
		s05 = inspect(
			company, template_name, native["fiscal_year"], targets, options, include_semantic_mapping=False
		)
		if s05["native_baseline"] != native:
			raise UnsupportedNativeResult("Independent native results changed or failed validation")
		if _template_snapshot(frappe.get_doc("Financial Report Template", template_name)) != snapshot:
			raise UnsupportedNativeResult("Template changed during prototype validation")
		year = _render_year(
			template_name, native, references, options or {}, s05, snapshot, retained_accounts
		)
		if configured and year["overall_readiness"] != "PASS":
			raise UnsupportedNativeResult(
				"Company Balance Sheet failed account coverage, formula, or native reconciliation checks"
			)
		out.append(year)
	return {
		"company": company,
		"template": template_name,
		"target_policy": "configured_company" if configured else "experimental_not_cfo_approved",
		"years": out,
	}


def _render_year(template_name, native, refs, options, s05, snapshot, retained_accounts):
	from erpnext.accounts.doctype.financial_report_template.financial_report_engine import (
		FinancialReportEngine,
		SegmentOrganizer,
	)

	selection_counts = dict(Counter(account["status"] for account in s05["accounts"]))
	formula_counts = dict(Counter(account["formula_status"] for account in s05["accounts"]))
	s05_verified_counts = dict(Counter(account["financial_total_inclusion"] for account in s05["accounts"]))
	result = {
		"fiscal_year": native["fiscal_year"],
		"start_date": native["start_date"],
		"as_of_date": native["as_of_date"],
		"native": native,
		"prototype": None,
		"presentation": None,
		"selection_coverage": {
			"status": "PASS"
			if s05["accounts"] and all(a["status"] == "covered_once" for a in s05["accounts"])
			else "NOT VERIFIED",
			"counts": selection_counts,
		},
		"formula_inclusion": {
			"status": "PASS"
			if s05["accounts"] and all(a["financial_total_inclusion"] == "verified" for a in s05["accounts"])
			else "NOT VERIFIED",
			"structural_counts": formula_counts,
			"s05_verification_counts": s05_verified_counts,
		},
		"native_profit_semantics": {"status": "NOT VERIFIED"},
		"overall_readiness": "NOT VERIFIED",
		"overall_readiness_scope": "isolated_numeric_and_structure_only",
		"production_readiness": "NOT VERIFIED",
		"semantic_mapping_review": "NOT EVALUATED",
		"presentation_verification": {
			"currency_metadata": "NOT VERIFIED",
			"rtl_rendering": "NOT TESTED",
			"print_pdf_export": "NOT TESTED",
		},
		"diagnostics": [],
		"ambiguous_template_rows": s05["ambiguous_rows"],
		"accounts": s05["accounts"],
		"retained_earnings": native["retained_earnings"],
	}
	if s05["ambiguous_rows"]:
		result["diagnostics"].append("Ambiguous or unsupported template account rows")
		return result
	template = frappe.get_doc("Financial Report Template", template_name)
	template.check_permission("read")
	if template.disabled or template.report_type != "Balance Sheet":
		raise UnsupportedNativeResult("Invalid native Balance Sheet template")
	rows_by_ref = {row.reference_code: row for row in template.rows if row.reference_code}
	if len(rows_by_ref) != len([r for r in template.rows if r.reference_code]):
		result["diagnostics"].append("Duplicate template references")
		return result
	try:
		_validate_contract(template, rows_by_ref, refs)
		proof = _profit_paths(rows_by_ref, refs)
	except (UnsupportedFormula, UnsupportedNativeResult) as exc:
		result["diagnostics"].append(str(exc))
		return result
	filters = frappe._dict(
		company=native["company"] if "company" in native else s05["company"],
		report_template=template_name,
		from_fiscal_year=native["fiscal_year"],
		to_fiscal_year=native["fiscal_year"],
		period_start_date=native["start_date"],
		period_end_date=native["as_of_date"],
		filter_based_on="Date Range",
		periodicity="Yearly",
		selected_view="Report",
		accumulated_values=1,
		finance_book=options.get("finance_book"),
		include_default_book_entries=options.get("include_default_book_entries", 1),
	)
	engine = FinancialReportEngine()
	context = engine._initialize_context(filters)
	if _template_snapshot(context.template) != snapshot:
		raise UnsupportedNativeResult("Template changed during native presentation")
	engine.collect_financial_data(context)
	details = context.raw_data["account_details"]
	sources_match = _source_consistency(s05["accounts"], details, context.period_list)
	if "current_asset" in refs:
		sources_match = sources_match and _source_membership_matches(s05["accounts"], details)
	if not sources_match:
		result["source_consistency"] = "NOT VERIFIED"
		result["diagnostics"].append("Native source accounts changed or do not reconcile")
		return result
	context.processed_rows = _processor(context, native, refs).process_all_rows()
	engine.format_report_data(context)
	by_ref = {rd.row.reference_code: rd for rd in context.processed_rows if rd.row.reference_code}
	values = {role: _one_value(by_ref[ref].values) for role, ref in refs.items()}
	organizer = SegmentOrganizer(context.processed_rows)
	placement = _placement(organizer, refs)
	columns = fix_segment_currency_columns(context.raw_data.get("columns", []))
	if not all(
		any(c.get("fieldname", "").startswith(prefix) for c in columns) for prefix in ("seg_0_", "seg_1_")
	):
		placement = False
	prototype = {
		"asset": values["asset"],
		"liability": values["liability"],
		"equity": values["equity"],
		"current_profit": values["current_profit"],
		"unclosed_profit": values["unclosed_profit"],
		"asset_total": values["asset_total"],
		"credit_total": values["credit_total"],
		"reconciliation_difference": values["asset_total"] - values["credit_total"],
	}
	prototype.update({role: values[role] for role in SECTIONS if role in refs})
	if "current_asset" in refs:
		prototype["retained_earnings"] = None
	if retained_accounts:
		prototype["retained_earnings"] = retained_earnings_balance(
			retained_accounts, s05["accounts"], refs["equity"], details, context.period_list[0].key
		)
		result["retained_earnings"] = {"status": "mapped"}
	result["prototype"] = prototype
	result["presentation"] = {"columns": columns, "rows": context.raw_data.get("formatted_data", [])}
	checks = {
		role: values[role] == native[field]
		for role, field in (
			("asset", "asset"),
			("liability", "liability"),
			("equity", "equity"),
			("current_profit", "current_profit"),
			("unclosed_profit", "unclosed_profit"),
			("asset_total", "asset"),
			("credit_total", "total"),
		)
	}
	result["reconciliation"] = checks
	result["source_consistency"] = "PASS" if sources_match else "NOT VERIFIED"
	profit_ok = (
		placement
		and all(proof[k]["status"] == "included_once" for k in ("current_profit", "unclosed_profit"))
		and checks["current_profit"]
		and checks["unclosed_profit"]
		and proof["absent_from_asset"]
	)
	result["native_profit_semantics"] = {
		"status": "PASS" if profit_ok else "NOT VERIFIED",
		"paths": proof,
		"row_status": native["profit_row_status"],
		"placement_verified": placement,
	}
	structural = bool(s05["accounts"]) and all(
		a["formula_status"] == "included_once" for a in s05["accounts"]
	)

	# S05 evaluates zero placeholders. A native-total mismatch alone is expected
	# when S06 later injects validated nonzero profit; all other S05 failures block.
	def account_proof(account):
		if account.get("financial_total_inclusion") == "verified":
			return True
		return (
			account["root_type"] in {"Liability", "Equity"}
			and account.get("formula_reason") == "native_total_mismatch"
			and account.get("native_template_target") == native["liability"] + native["equity"]
			and account.get("native_balance_sheet_target") == native["total"]
		)

	account_proofs = all(account_proof(a) for a in s05["accounts"])
	formula_ok = (
		structural
		and account_proofs
		and sources_match
		and all(checks.values())
		and profit_ok
		and _allowed_sources(proof, refs)
		and _section_roots_match(s05["accounts"], refs)
	)
	result["formula_inclusion"]["integrated_status"] = "PASS" if formula_ok else "NOT VERIFIED"
	if not all(checks.values()):
		result["diagnostics"].append("Native and prototype row values differ")
	if not placement:
		result["diagnostics"].append("Two-sided placement not verified")
	if not _allowed_sources(proof, refs):
		result["diagnostics"].append("Unexpected source in final formula")
	if (
		result["selection_coverage"]["status"] == "PASS"
		and formula_ok
		and profit_ok
		and prototype["reconciliation_difference"] == 0
	):
		result["overall_readiness"] = "PASS"
	return result


def _validate_contract(template, rows, refs):
	if not any(row.data_source == "Column Break" for row in template.rows):
		raise UnsupportedNativeResult("Native two-sided column break is required")
	if any(row.data_source == "Custom API" for row in template.rows):
		raise UnsupportedNativeResult("Custom API rows are unsupported")
	for role, ref in refs.items():
		row = rows.get(ref)
		if not row:
			raise UnsupportedNativeResult(f"Missing prototype role {role}")
		grouped = role in {"asset", "liability"} and "current_asset" in refs
		if grouped:
			_validate_section_subtotal(role, ref, rows, refs)
		if (
			(role in {"asset", "liability", "equity"} or role in SECTIONS)
			and not grouped
			and (row.data_source != "Account Data" or row.balance_type != "Closing Balance")
		):
			raise UnsupportedNativeResult(f"Invalid account source role {role}")
		if role in SECTIONS and (row.hidden_calculation or row.hide_when_empty):
			raise UnsupportedNativeResult(f"Hidden classification row {role}")
		if role in {"current_profit", "unclosed_profit"} and (
			row.data_source != "Calculated Amount"
			or not isinstance(row.calculation_formula, str)
			or row.calculation_formula.strip() != "0"
			or row.reverse_sign
			or row.hidden_calculation
			or row.hide_when_empty
		):
			raise UnsupportedNativeResult(f"Invalid native profit placeholder {role}")
		if role in {"asset_total", "credit_total"} and (row.hidden_calculation or row.hide_when_empty):
			raise UnsupportedNativeResult(f"Hidden prototype total {role}")
	for row in template.rows:
		if row.data_source == "Calculated Amount":
			if not row.reference_code:
				raise UnsupportedNativeResult("Calculated row requires a reference")
			_trace_target(row.reference_code, rows)


def _validate_section_subtotal(role, ref, rows, refs):
	if rows[ref].data_source != "Calculated Amount":
		raise UnsupportedNativeResult(f"Expected a calculated subtotal for {role}")
	paths = _trace_target(ref, rows)
	for path in paths:
		source = rows[path["source"]]
		expected = -1 if source.reverse_sign else 1
		if path["coefficient"] != expected:
			raise UnsupportedNativeResult(f"Unexpected subtotal sign for {role}")
	if Counter(path["source"] for path in paths) != Counter(
		[refs[f"noncurrent_{role}"], refs[f"current_{role}"]]
	):
		raise UnsupportedNativeResult(f"Invalid classification subtotal for {role}")


def _section_roots_match(accounts, refs):
	roots = {refs[role]: root for role, root in SECTIONS.items() if role in refs}
	if roots:
		roots[refs["equity"]] = "Equity"
	return all(
		account["root_type"] == roots.get(row["reference"], account["root_type"])
		for account in accounts
		for row in account["rows"]
	)


def _source_membership_matches(accounts, details):
	expected = defaultdict(set)
	for account in accounts:
		for row in account["rows"]:
			expected[row["reference"]].add(account["account"])
	return {ref: set(rows) for ref, rows in details.items() if rows} == dict(expected)


def _profit_paths(rows, refs):
	mock = dict(rows)
	for role in ("current_profit", "unclosed_profit"):
		mock[refs[role]] = frappe._dict(data_source="Account Data", reverse_sign=0)
	asset_paths = _trace_target(refs["asset_total"], mock)
	credit_paths = _trace_target(refs["credit_total"], mock)
	result = {
		"asset_sources": sorted({p["source"] for p in asset_paths}),
		"credit_sources": sorted({p["source"] for p in credit_paths}),
	}
	for role in ("current_profit", "unclosed_profit"):
		paths = [p for p in credit_paths if p["source"] == refs[role]]
		coefficient = sum(p["coefficient"] for p in paths)
		status = (
			"included_once"
			if len(paths) == 1 and coefficient == 1
			else "omitted"
			if not paths
			else "cancelled"
			if coefficient == 0
			else "net_once_multiple_paths"
			if coefficient == 1
			else "duplicated"
			if coefficient > 1
			else "unexpected_sign"
		)
		result[role] = {"status": status, "coefficient": coefficient, "paths": paths}
	result["absent_from_asset"] = not any(
		p["source"] in {refs["current_profit"], refs["unclosed_profit"]} for p in asset_paths
	)
	return result


def _allowed_sources(proof, refs):
	assets = {refs["noncurrent_asset"], refs["current_asset"]} if "current_asset" in refs else {refs["asset"]}
	liabilities = (
		{refs["noncurrent_liability"], refs["current_liability"]}
		if "current_liability" in refs
		else {refs["liability"]}
	)
	return set(proof["asset_sources"]) == assets and set(proof["credit_sources"]) == liabilities | {
		refs["equity"],
		refs["current_profit"],
		refs["unclosed_profit"],
	}


def _template_digest(template):
	from hashlib import sha256

	return sha256(frappe.as_json(_template_snapshot(template)).encode()).hexdigest()


def _template_snapshot(template):
	fields = (
		"idx",
		"reference_code",
		"display_name",
		"data_source",
		"calculation_formula",
		"balance_type",
		"reverse_sign",
		"hidden_calculation",
		"hide_when_empty",
		"fieldtype",
		"advanced_filtering",
		"indentation_level",
		"color",
		"bold_text",
		"italic_text",
	)
	return (
		template.get("name"),
		template.get("modified"),
		template.get("disabled"),
		template.get("report_type"),
		tuple(tuple(row.get(field) for field in fields) for row in template.rows),
	)


def _source_consistency(accounts, details, periods):
	if len(periods) != 1:
		return False
	for account in accounts:
		for row in account["rows"]:
			detail = details.get(row["reference"], {}).get(account["account"])
			period = detail.get_period(periods[0].key) if detail else None
			if period is None:
				return False
			try:
				actual = Decimal(str(period.closing))
				expected = Decimal(str(account["closing_debit_minus_credit"])) * (
					-1 if row["reverse_sign"] else 1
				)
			except (InvalidOperation, ValueError):
				return False
			if (
				not actual.is_finite()
				or not expected.is_finite()
				or abs(actual - expected) > Decimal("0.000001")
			):
				return False
	return True


def _placement(organizer, refs):
	positions = {}
	for section in organizer.sections:
		for segment in section.segments:
			for position, row in enumerate(segment.rows):
				ref = row.row.reference_code
				if ref in refs.values():
					positions.setdefault(ref, []).append(
						(segment.index, section.index, position, row.row.idx)
					)
	if any(len(positions.get(ref, [])) != 1 for ref in refs.values()):
		return False
	where = {role: positions[ref][0] for role, ref in refs.items()}
	if not all(where[role][0] == 0 for role in ("asset", "asset_total")) or not all(
		where[role][0] == 1
		for role in ("liability", "equity", "current_profit", "unclosed_profit", "credit_total")
	):
		return False
	if "current_asset" in refs:
		for side, group in (
			(0, ("noncurrent_asset", "current_asset", "asset")),
			(1, ("equity", "noncurrent_liability", "current_liability", "liability")),
		):
			if any(where[role][0] != side for role in group):
				return False
			order = [where[role][3] for role in group]
			if order != sorted(order):
				return False
	if where["asset_total"][1:3] != where["credit_total"][1:3]:
		return False
	if any(not isinstance(where[role][3], int) for role in refs):
		return False
	return where["asset"][3] < where["asset_total"][3] and all(
		where[role][3] < where["credit_total"][3]
		for role in ("liability", "equity", "current_profit", "unclosed_profit")
	)


def _one_value(values):
	if len(values) != 1 or isinstance(values[0], bool) or not isinstance(values[0], (int, float, Decimal)):
		raise UnsupportedNativeResult("Invalid native template period value")
	try:
		value = Decimal(str(values[0]))
	except (InvalidOperation, ValueError):
		raise UnsupportedNativeResult("Invalid native template amount") from None
	if not value.is_finite():
		raise UnsupportedNativeResult("Invalid native template amount")
	return value


def _processor(context, native, refs):
	from erpnext.accounts.doctype.financial_report_template.financial_report_engine import (
		FormulaCalculator,
		RowData,
		RowProcessor,
	)

	class NativeProfitProcessor(RowProcessor):
		def _process_formula_row(self, row):
			if row.reference_code in {refs["current_profit"], refs["unclosed_profit"]}:
				role = "current_profit" if row.reference_code == refs["current_profit"] else "unclosed_profit"
				amount = native[role]
				calc = FormulaCalculator(self.row_values, self.period_list)
				try:
					quantized = amount.quantize(Decimal(1).scaleb(-calc.precision))
				except InvalidOperation:
					raise UnsupportedNativeResult("Native profit precision cannot be preserved") from None
				if amount != quantized:
					raise UnsupportedNativeResult("Native profit precision cannot be preserved")
				try:
					converted = float(amount)
				except (OverflowError, ValueError):
					raise UnsupportedNativeResult("Native profit cannot be represented safely") from None
				if not math.isfinite(converted) or Decimal(str(converted)) != amount:
					raise UnsupportedNativeResult("Native profit cannot be represented safely")
				values = [converted]
			else:
				calc = FormulaCalculator(self.row_values, self.period_list)
				if calc.validator.validate(row).issues:
					raise UnsupportedNativeResult("Native formula validation failed")
				try:
					probe = frappe.safe_eval(
						row.calculation_formula.strip(), eval_globals=None, eval_locals=calc._build_context(0)
					)
				except Exception as exc:
					raise UnsupportedNativeResult("Native formula evaluation failed") from exc
				try:
					valid = (
						not isinstance(probe, bool)
						and isinstance(probe, (int, float))
						and math.isfinite(probe)
					)
				except (OverflowError, ValueError):
					valid = False
				if not valid:
					raise UnsupportedNativeResult("Invalid native formula value")
				# Native flt() hides conversion errors; use its rounding primitive directly.
				try:
					value = rounded(float(probe * (-1 if row.reverse_sign else 1)), calc.precision)
				except Exception as exc:
					raise UnsupportedNativeResult("Native formula rounding failed") from exc
				values = [value]
				if not math.isfinite(values[0]):
					raise UnsupportedNativeResult("Native formula result failed validation")
			if row.reference_code:
				self.row_values[row.reference_code] = values
			return RowData(row=row, values=values)

	return NativeProfitProcessor(context)
