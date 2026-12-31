"""Isolated S02 experiment: parse the ERPNext 16.62 native balance-sheet result.

Not whitelisted, not connected to any public report. Rejects ambiguous results.
"""

from decimal import Decimal, InvalidOperation

import erpnext
import frappe
from frappe import _


class UnsupportedNativeResult(ValueError):
	"""The native result cannot be interpreted safely by this prototype."""


def parse_native_result(result, *, version=None):
	if frappe.__version__ != "16.65.0" or (version or erpnext.__version__) != "16.62.0":
		raise UnsupportedNativeResult("Unsupported ERPNext version")
	if not isinstance(result, (list, tuple)) or len(result) < 2:
		raise UnsupportedNativeResult("Native result has no columns or rows")
	columns, rows = result[:2]
	if not isinstance(columns, list) or not isinstance(rows, list):
		raise UnsupportedNativeResult("Invalid native result structure")
	keys = [
		c.get("fieldname")
		for c in columns
		if c.get("fieldtype") == "Currency" and c.get("fieldname") != "total"
	]
	if not keys or len(set(keys)) != len(keys) or any(not isinstance(k, str) or not k for k in keys):
		raise UnsupportedNativeResult("Invalid native period columns")
	labels = {
		key: "'" + _(name) + "'"
		for key, name in {
			"asset": "Total Asset (Debit)",
			"liability": "Total Liability (Credit)",
			"equity": "Total Equity (Credit)",
			"total": "Total (Credit)",
			"profit": "Provisional Profit / Loss (Credit)",
			"unclosed": "Unclosed Fiscal Years Profit / Loss (Credit)",
		}.items()
	}
	for kind, root, side in (
		("asset", "Asset", "Debit"),
		("liability", "Liability", "Credit"),
		("equity", "Equity", "Credit"),
	):
		labels[kind] = "'" + _("Total {0} ({1})").format(_(root), _(side)) + "'"
	if len(set(labels.values())) != len(labels):
		raise UnsupportedNativeResult("Ambiguous translated native labels")
	found = {}
	for kind, label in labels.items():
		matches = [(i, r) for i, r in enumerate(rows) if isinstance(r, dict) and r.get("account") == label]
		if len(matches) > 1:
			raise UnsupportedNativeResult(f"Duplicate native {kind} row")
		if matches:
			found[kind] = matches[0]
	if not all(k in found for k in ("asset", "liability", "equity", "total")):
		raise UnsupportedNativeResult("Missing required native totals")
	if [found[k][0] for k in ("asset", "liability", "equity", "total")] != sorted(
		found[k][0] for k in ("asset", "liability", "equity", "total")
	):
		raise UnsupportedNativeResult("Unexpected native total order")
	if found["total"][0] != len(rows) - 1:
		raise UnsupportedNativeResult("Native grand total must be the final row")
	for kind in ("asset", "liability", "equity"):
		index = found[kind][0]
		if index + 1 >= len(rows) or rows[index + 1] != {}:
			raise UnsupportedNativeResult(f"Missing native separator after {kind} total")
	last = found["total"][0]
	profit = found.get("profit")
	anonymous = [
		(i, row) for i, row in enumerate(rows) if isinstance(row, dict) and row and not row.get("account")
	]
	if profit is None:
		if len(anonymous) != 1 or anonymous[0][0] != last - 1:
			raise UnsupportedNativeResult("Missing or ambiguous zero-profit row")
		profit = anonymous[0]
		if set(profit[1]) != set(keys) | {"total"}:
			raise UnsupportedNativeResult("Unexpected unnamed profit row shape")
	elif anonymous or profit[0] != last - 1:
		raise UnsupportedNativeResult("Unexpected anonymous row or profit position")
	unclosed = found.get("unclosed")
	if unclosed and unclosed[0] != profit[0] - 1:
		raise UnsupportedNativeResult("Unexpected unclosed-profit position")
	if (unclosed or profit)[0] != found["equity"][0] + 2:
		raise UnsupportedNativeResult("Unexpected rows between native equity and profit")

	def number(row, field):
		if field not in row or isinstance(row[field], bool) or row[field] is None:
			raise UnsupportedNativeResult(f"Missing or invalid amount {field}")
		try:
			value = Decimal(str(row[field]))
		except (InvalidOperation, ValueError):
			raise UnsupportedNativeResult(f"Invalid amount {field}") from None
		if not value.is_finite():
			raise UnsupportedNativeResult(f"Non-finite amount {field}")
		return value

	totals = {
		kind: {k: number(found[kind][1], k) for k in keys}
		for kind in ("asset", "liability", "equity", "total")
	}
	current = {k: number(profit[1], k) for k in keys}
	prior = {k: number(unclosed[1], k) for k in keys} if unclosed else {k: Decimal(0) for k in keys}
	if not found.get("profit") and any(current.values()):
		raise UnsupportedNativeResult("Unnamed profit is not zero")
	if not found.get("profit") and number(profit[1], "total") != 0:
		raise UnsupportedNativeResult("Unnamed profit total is not zero")
	# Native check_opening_balance determines whether the prior-profit row exists.
	opening = sum(
		(
			number(found[k][1], "opening_balance") * sign
			for k, sign in (("asset", 1), ("liability", -1), ("equity", -1))
		),
		Decimal(0),
	)
	precision = int(frappe.db.get_default("float_precision") or 2)
	opening = opening.quantize(Decimal(1).scaleb(-precision))
	if bool(opening) != bool(unclosed) or (unclosed and any(v != opening for v in prior.values())):
		raise UnsupportedNativeResult("Unclosed-profit row disagrees with native opening totals")
	for k in keys:
		if abs(totals["asset"][k] - totals["total"][k]) > Decimal("0.000001") or abs(
			totals["liability"][k] + totals["equity"][k] + prior[k] + current[k] - totals["total"][k]
		) > Decimal("0.000001"):
			raise UnsupportedNativeResult(f"Native totals do not reconcile for {k}")
	return {
		"periods": keys,
		"current_profit": current,
		"unclosed_profit": prior,
		"profit_row_status": {
			"current": "named" if found.get("profit") else "validated_unnamed_zero",
			"unclosed": "named" if unclosed else "validated_absent_zero",
		},
		**totals,
	}


def require_disposable_site():
	import json
	from pathlib import Path

	marker = Path(frappe.get_site_path(".agent-harness-disposable.json"))
	try:
		data = json.loads(marker.read_text())
	except (OSError, ValueError):
		raise UnsupportedNativeResult("Disposable site marker required") from None
	if data.get("disposable") is not True or data.get("app") != "hamers_item_coding":
		raise UnsupportedNativeResult("Invalid disposable site marker")


def execute_isolated(filters):
	"""Run the non-whitelisted experiment on the marked S00 worker only."""
	require_disposable_site()
	if not isinstance(filters, dict) or filters.get("company") != "S00 Synthetic IRR":
		raise UnsupportedNativeResult("Only the isolated S00 fixture is supported")
	return _execute_native(filters)


def _execute_native(filters):
	from erpnext.accounts.report.balance_sheet import balance_sheet

	from hamers_item_coding.eiva_cfo_reporting.desktop_trial_balance import require_reporting

	allowed = {
		"company",
		"from_fiscal_year",
		"to_fiscal_year",
		"period_start_date",
		"period_end_date",
		"filter_based_on",
		"periodicity",
		"accumulated_values",
		"selected_view",
		"finance_book",
		"include_default_book_entries",
	}
	if not isinstance(filters, dict) or set(filters) - allowed:
		raise UnsupportedNativeResult("Unsupported report filters")
	if (
		filters.get("filter_based_on") != "Date Range"
		or filters.get("periodicity") not in ("Yearly", "Quarterly")
		or filters.get("selected_view") != "Report"
		or filters.get("accumulated_values") not in (1, True)
	):
		raise UnsupportedNativeResult("Unsupported period or report mode")
	for key in ("from_fiscal_year", "to_fiscal_year", "period_start_date", "period_end_date"):
		if not isinstance(filters.get(key), str) or not filters[key]:
			raise UnsupportedNativeResult(f"Missing or invalid {key}")
	# Native accumulated comparative profit spans the selected years; it is not
	# necessarily the profit for each individual fiscal year. Do not relabel it.
	if filters["from_fiscal_year"] != filters["to_fiscal_year"]:
		raise UnsupportedNativeResult("Comparisons across fiscal years are not supported by this prototype")
	if filters.get("include_default_book_entries") not in (0, 1, False, True):
		raise UnsupportedNativeResult("Invalid default finance-book setting")
	if filters.get("finance_book") and not isinstance(filters["finance_book"], str):
		raise UnsupportedNativeResult("Invalid finance book")
	require_reporting("Eiva Semantic Balance Sheet", filters)
	for key in ("from_fiscal_year", "to_fiscal_year"):
		frappe.has_permission("Fiscal Year", "select", filters[key], throw=True)
	from frappe.utils import getdate

	year = frappe.db.get_value(
		"Fiscal Year", filters["from_fiscal_year"], ["year_start_date", "year_end_date"], as_dict=True
	)
	try:
		start, end = getdate(filters["period_start_date"]), getdate(filters["period_end_date"])
	except (ValueError, TypeError):
		raise UnsupportedNativeResult("Invalid period dates") from None
	if not year or not year.year_start_date <= start <= end <= year.year_end_date:
		raise UnsupportedNativeResult("Period dates must lie within the selected fiscal year")
	if filters.get("finance_book"):
		frappe.has_permission("Finance Book", "select", filters["finance_book"], throw=True)
	# Native errors propagate: never convert an exception into a numerical zero.
	native_filters = frappe._dict(filters.copy())
	result = balance_sheet.execute(native_filters)
	try:
		return parse_native_result(result)
	except UnsupportedNativeResult as exc:
		if str(exc) != "Missing required native totals":
			raise
		from hamers_item_coding.eiva_cfo_reporting.s03_zero_liability import restore_verified_liability_total

		return parse_native_result(restore_verified_liability_total(result, native_filters))
