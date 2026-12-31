"""Conservative, non-whitelisted formula-path diagnostics for the S04 worker."""

import ast
import math
from collections import Counter
from decimal import Decimal

import frappe
from frappe.utils import rounded

from hamers_item_coding.eiva_cfo_reporting.s02_native_profit import UnsupportedNativeResult
from hamers_item_coding.eiva_cfo_reporting.s04_account_coverage import (
	_inspect_company_coverage,
	inspect_coverage,
)


class UnsupportedFormula(ValueError):
	"""A formula path cannot be proved by this diagnostic."""


def inspect_formula_inclusion(
	company, template_name, fiscal_year, targets, options=None, *, include_semantic_mapping=True
):
	"""Trace account selections to explicitly supplied final references.

	Each target has ``reference`` and ``native_total`` (asset, liability,
	equity or total). Target meaning requires financial approval.
	"""
	from hamers_item_coding.eiva_cfo_reporting.s03_fiscal_comparison import compare_fiscal_years

	return _inspect_company_formula(
		company,
		template_name,
		fiscal_year,
		targets,
		options,
		include_semantic_mapping=include_semantic_mapping,
		inspect=inspect_coverage,
		compare=compare_fiscal_years,
	)


def _inspect_company_formula(
	company,
	template_name,
	fiscal_year,
	targets,
	options,
	*,
	include_semantic_mapping=False,
	inspect=_inspect_company_coverage,
	compare=None,
):
	from erpnext.accounts.doctype.financial_report_template.financial_report_engine import (
		DataCollector,
		DependencyResolver,
		FormulaCalculator,
	)
	from erpnext.accounts.doctype.financial_report_template.financial_report_validation import (
		DependencyValidator,
	)
	from erpnext.accounts.report.financial_statements import get_period_list

	from hamers_item_coding.eiva_cfo_reporting.s03_fiscal_comparison import _compare_company_years

	if not isinstance(targets, dict) or set(targets) != {"Asset", "Liability", "Equity"}:
		raise UnsupportedNativeResult("Explicit targets for Asset, Liability and Equity are required")
	for root, target in targets.items():
		if not isinstance(target, dict) or set(target) != {"reference", "native_total"}:
			raise UnsupportedNativeResult("Each target needs reference and native_total")
		if not isinstance(target["reference"], str) or not target["reference"]:
			raise UnsupportedNativeResult("Invalid target reference")
		allowed = {"Asset": {"asset"}, "Liability": {"liability", "total"}, "Equity": {"equity", "total"}}
		if not isinstance(target["native_total"], str) or target["native_total"] not in allowed[root]:
			raise UnsupportedNativeResult("Invalid native comparison target")
	selection = inspect(
		company, template_name, fiscal_year, options, include_semantic_mapping=include_semantic_mapping
	)
	template = frappe.get_doc("Financial Report Template", template_name)
	template.check_permission("read")
	for doctype, fieldname in (
		("Financial Report Template", "disabled"),
		("Financial Report Row", "hide_when_empty"),
	):
		field = frappe.get_meta(doctype).get_field(fieldname)
		if field and (field.permlevel or field.get("mask")):
			raise UnsupportedNativeResult("Field-restricted formula analysis is unsupported")
	if template.disabled:
		raise UnsupportedNativeResult("Disabled financial report template")
	refs = [r.reference_code for r in template.rows if r.reference_code]
	counts = Counter(refs)
	rows = {r.reference_code: r for r in template.rows if r.reference_code and counts[r.reference_code] == 1}
	order = {}
	order_error = None
	if any(count != 1 for count in counts.values()):
		order_error = "duplicate_template_reference"
	else:
		try:
			if DependencyValidator(template).validate().issues:
				order_error = "native_dependency_validation_failed"
			else:
				ordered_rows = DependencyResolver(template).get_processing_order()
				order = {row.reference_code: i for i, row in enumerate(ordered_rows) if row.reference_code}
		except Exception:
			order_error = "native_processing_order_unavailable"
	base_filters = frappe._dict(
		company=company,
		from_fiscal_year=fiscal_year,
		to_fiscal_year=fiscal_year,
		period_start_date=selection["start_date"],
		period_end_date=selection["as_of_date"],
		filter_based_on="Date Range",
		periodicity="Yearly",
		selected_view="Report",
		accumulated_values=1,
		finance_book=(options or {}).get("finance_book"),
		include_default_book_entries=(options or {}).get("include_default_book_entries", 1),
	)
	periods = get_period_list(
		base_filters.from_fiscal_year,
		base_filters.to_fiscal_year,
		base_filters.period_start_date,
		base_filters.period_end_date,
		base_filters.filter_based_on,
		base_filters.periodicity,
		company=company,
	)
	if len(periods or []) != 1:
		raise UnsupportedNativeResult("Expected one native fiscal-year period")
	collector = DataCollector(base_filters, periods)
	for row in template.rows:
		if row.data_source == "Account Data" and row.reference_code in rows:
			# S04 marks invalid or opaque filters ambiguous. Do not query them here.
			if not selection["ambiguous_rows"]:
				collector.add_account_request(row)
	collected = collector.collect_all_data()
	source_values = collected["summary"]
	account_details = collected["account_details"]
	known_bs_refs = {row["reference"] for account in selection["accounts"] for row in account["rows"]}
	try:
		native = (compare or _compare_company_years)(company, [fiscal_year], options)[0]
		native_error = None
	except (UnsupportedNativeResult, frappe.ValidationError) as exc:
		native = None
		native_error = str(exc)
	results = []
	for account in selection["accounts"]:
		target = targets[account["root_type"]]
		entry = dict(account)
		entry.update(
			{
				"formula_status": "ambiguous",
				"formula_reason": None,
				"financial_total_inclusion": "not_verified",
				"target_reference": target["reference"],
				"target_policy": "caller_supplied_not_approved",
				"paths": [],
				"effective_coefficient": None,
				"formula_effective_status": "not_verified",
			}
		)
		if account["status"] == "ambiguous":
			entry["formula_reason"] = "account_selection_ambiguous"
		elif not account["rows"]:
			entry.update(formula_status="not_selected", formula_reason="no_account_data_row")
		else:
			try:
				paths = _trace_target(target["reference"], rows)
				relevant = [
					path for path in paths if path["source"] in {r["reference"] for r in account["rows"]}
				]
				coefficient = sum(path["coefficient"] for path in relevant)
				entry["paths"] = relevant
				entry["effective_coefficient"] = coefficient
				expected = 1 if account["root_type"] == "Asset" else -1
				entry["formula_status"] = _classify(account, relevant, coefficient, expected)
				entry["formula_effective_status"] = _classify(
					{"status": "covered_once"}, relevant, coefficient, expected
				)
				entry["formula_reason"] = "structural_path_only"
				if entry["formula_status"] == "included_once":
					_verify_inclusion(
						entry,
						target,
						paths,
						rows,
						account_details,
						source_values,
						periods,
						FormulaCalculator,
						native,
						known_bs_refs,
						order,
						order_error,
					)
			except UnsupportedFormula as exc:
				entry.update(
					formula_status="ambiguous",
					formula_reason=str(exc),
					financial_total_inclusion="not_verified",
				)
		results.append(entry)
	return {
		**selection,
		"accounts": results,
		"assurance": "selection_and_conservative_formula_paths",
		"targets": targets,
		"native_baseline": native,
		"native_baseline_error": native_error,
		"scope_note": "Targets are caller supplied; special profit and unsupported formulas are not verified.",
	}


def _classify(account, paths, coefficient, expected):
	if account["status"] == "overlap":
		return "overlapping_sources"
	if not paths:
		return "not_in_final_total"
	if coefficient == 0:
		return "cancelled"
	if coefficient == expected:
		return "included_once"
	if coefficient * expected > 1:
		return "repeated"
	return "unexpected_sign"


def _trace_target(target, rows):
	"""Return signed paths; do not evaluate any financial values."""
	remaining = 4096

	def consume():
		nonlocal remaining
		remaining -= 1
		if remaining < 0:
			raise UnsupportedFormula("formula_path_limit_exceeded")

	def walk(ref, trail, multiplier):
		consume()
		if len(trail) >= 32:
			raise UnsupportedFormula("formula_depth_limit_exceeded")
		if ref in trail:
			raise UnsupportedFormula("cyclic_formula_reference")
		row = rows.get(ref)
		if not row:
			raise UnsupportedFormula("missing_or_duplicate_reference")
		trail = [*trail, ref]
		sign = multiplier * (-1 if row.reverse_sign else 1)
		if row.data_source == "Account Data":
			return [{"source": ref, "path": trail, "coefficient": sign}]
		if row.data_source != "Calculated Amount" or not row.calculation_formula:
			raise UnsupportedFormula("unsupported_source_in_formula")
		if not isinstance(row.calculation_formula, str):
			raise UnsupportedFormula("invalid_formula_syntax")
		if len(row.calculation_formula) > 4096:
			raise UnsupportedFormula("formula_length_limit_exceeded")
		try:
			expression = ast.parse(row.calculation_formula.strip(), mode="eval").body
		except (SyntaxError, ValueError, RecursionError):
			raise UnsupportedFormula("invalid_formula_syntax") from None
		return expression_paths(expression, trail, sign)

	def expression_paths(node, trail, sign, depth=0):
		consume()
		if depth >= 16:
			raise UnsupportedFormula("formula_expression_depth_limit_exceeded")
		if isinstance(node, ast.Name):
			return walk(node.id, trail, sign)
		if isinstance(node, ast.BinOp) and isinstance(node.op, (ast.Add, ast.Sub)):
			return expression_paths(node.left, trail, sign, depth + 1) + expression_paths(
				node.right, trail, sign * (-1 if isinstance(node.op, ast.Sub) else 1), depth + 1
			)
		if isinstance(node, ast.UnaryOp) and isinstance(node.op, (ast.UAdd, ast.USub)):
			return expression_paths(
				node.operand, trail, sign * (-1 if isinstance(node.op, ast.USub) else 1), depth + 1
			)
		if isinstance(node, ast.Constant) and type(node.value) in (int, float) and node.value == 0:
			return []
		raise UnsupportedFormula("unsupported_non_linear_or_constant_formula")

	return walk(target, [], 1)


def _verify_inclusion(
	entry,
	target,
	paths,
	rows,
	details,
	source_values,
	periods,
	calculator_type,
	native,
	known_bs_refs,
	order,
	order_error,
):
	"""Verify native source values and the requested native final total."""
	if native is None:
		entry["formula_reason"] = "native_baseline_unavailable"
		return
	if order_error:
		entry["formula_reason"] = order_error
		return
	if any(
		any(ref not in order for ref in path["path"])
		or any(
			order[parent] <= order[child]
			for parent, child in zip(path["path"], path["path"][1:], strict=False)
		)
		for path in paths
	):
		entry["formula_reason"] = "native_dependency_order_mismatch"
		return
	if getattr(rows[target["reference"]], "hidden_calculation", False):
		entry["formula_reason"] = "hidden_target_not_verified"
		return
	# Profit/loss sources and unclosed profit need a separate approved adapter.
	bs_refs = {r["reference"] for r in entry["rows"]}
	all_bs_refs = set()
	allowed_roots = {
		"asset": {"Asset"},
		"liability": {"Liability"},
		"equity": {"Equity"},
		"total": {"Liability", "Equity"},
	}[target["native_total"]]
	for source in {p["source"] for p in paths}:
		if source not in known_bs_refs:
			entry["formula_reason"] = "special_or_empty_source_not_verified"
			return
		for name in details.get(source, {}):
			root = frappe.db.get_value("Account", name, "root_type")
			if root not in ("Asset", "Liability", "Equity"):
				entry["formula_reason"] = "special_profit_path_not_verified"
				return
			if root not in allowed_roots:
				entry["formula_reason"] = "cross_category_path_not_verified"
				return
		all_bs_refs.add(source)
	if not bs_refs <= all_bs_refs:
		entry["formula_reason"] = "source_not_in_target"
		return
	for row in entry["rows"]:
		detail = details.get(row["reference"], {}).get(entry["account"])
		period = detail.get_period(periods[0].key) if detail else None
		if period is None:
			entry["formula_reason"] = "native_source_account_missing"
			return
		expected = Decimal(str(entry["closing_debit_minus_credit"])) * (-1 if row["reverse_sign"] else 1)
		if abs(Decimal(str(period.closing)) - expected) > Decimal("0.000001"):
			entry["formula_reason"] = "native_template_and_balance_sheet_account_mismatch"
			return
	# Native rounds every calculated row. Reject fractional cents in source values
	# rather than claim symbolic paths preserve every rounding behavior.
	precision = calculator_type({}, periods).precision
	unit = Decimal(1).scaleb(-precision)
	for values in source_values.values():
		for value in values:
			d = Decimal(str(value))
			if not d.is_finite() or d != d.quantize(unit):
				entry["formula_reason"] = "rounding_path_not_verified"
				return
	cache = dict(source_values)

	def native_value(ref):
		if ref in cache:
			return cache[ref]
		row = rows[ref]
		# A referenced calculated row may be the supported constant zero and
		# therefore have no leaf path; the native evaluator still needs its value.
		_trace_target(ref, rows)
		expression = ast.parse(row.calculation_formula.strip(), mode="eval")
		dependencies = {node.id for node in ast.walk(expression) if isinstance(node, ast.Name)}
		for dep in dependencies:
			if dep not in order or ref not in order or order[dep] >= order[ref]:
				raise UnsupportedFormula("native_dependency_order_mismatch")
			native_value(dep)
		calculator = calculator_type(cache, periods)
		if calculator.validator.validate(row).issues:
			raise UnsupportedFormula("native_formula_validation_failed")
		try:
			probe = frappe.safe_eval(
				row.calculation_formula.strip(), eval_globals=None, eval_locals=calculator._build_context(0)
			)
		except Exception as exc:
			raise UnsupportedFormula("native_formula_execution_failed") from exc
		try:
			valid = not isinstance(probe, bool) and isinstance(probe, (int, float)) and math.isfinite(probe)
		except (OverflowError, ValueError):
			valid = False
		if not valid:
			raise UnsupportedFormula("invalid_native_formula_result")
		# Native flt() hides conversion errors; use its rounding primitive directly.
		try:
			value = rounded(float(probe * (-1 if row.reverse_sign else 1)), calculator.precision)
		except Exception as exc:
			raise UnsupportedFormula("native_rounding_failed") from exc
		values = [value]
		if len(values) != 1 or not Decimal(str(values[0])).is_finite():
			raise UnsupportedFormula("invalid_native_formula_result")
		cache[ref] = values
		return values

	actual = Decimal(str(native_value(target["reference"])[0]))
	expected_total = Decimal(str(native[target["native_total"]]))
	entry["native_template_target"] = actual
	entry["native_balance_sheet_target"] = expected_total
	if getattr(rows[target["reference"]], "hide_when_empty", False) and abs(actual) <= Decimal("0.01"):
		entry["formula_reason"] = "empty_target_hidden_by_native_formatter"
		return
	if actual != expected_total:
		entry["formula_reason"] = "native_total_mismatch"
		return
	entry["financial_total_inclusion"] = "verified"
	entry["formula_reason"] = "native_account_and_total_reconciled"
