"""Verify an omitted liability section using the installed native calculation.

Only called by the authorized, disposable S02 entry point after native execute.
"""

import copy
from decimal import Decimal, InvalidOperation

import frappe
from frappe import _

from hamers_item_coding.eiva_cfo_reporting.s02_native_profit import UnsupportedNativeResult


def restore_verified_liability_total(result, filters):
	from erpnext.accounts.report import financial_statements as native

	if not isinstance(result, (list, tuple)) or len(result) != 6:
		raise UnsupportedNativeResult("Unexpected native result schema")
	columns, rows = result[:2]
	if not isinstance(columns, list) or not isinstance(rows, list) or not rows:
		raise UnsupportedNativeResult("Empty or invalid native result")
	keys = [
		c.get("fieldname")
		for c in columns
		if c.get("fieldtype") == "Currency" and c.get("fieldname") != "total"
	]
	if not keys or len(set(keys)) != len(keys) or any(not isinstance(k, str) or not k for k in keys):
		raise UnsupportedNativeResult("Invalid native period columns")
	f = frappe._dict(copy.deepcopy(filters))
	periods = native.build_period_list(f)
	if not periods or [p.key for p in periods] != keys:
		raise UnsupportedNativeResult("Native period schema does not match the requested period")
	f.period_start_date = periods[0].year_start_date

	def section(root, side, show_zero=False):
		section_filters = frappe._dict(copy.deepcopy(f))
		section_filters.show_zero_values = show_zero
		return native.get_data(
			f.company,
			root,
			side,
			periods,
			only_current_fiscal_year=False,
			filters=section_filters,
			accumulated_values=f.accumulated_values,
		)

	asset = section("Asset", "Debit")
	liability = section("Liability", "Credit")
	equity = section("Equity", "Credit")
	if liability not in (None, []):
		raise UnsupportedNativeResult("Missing liability total despite a native liability section")
	if not asset or not equity or rows[: len(asset) + len(equity)] != asset + equity:
		raise UnsupportedNativeResult("Native asset/equity sections do not match the full result")

	all_accounts = native.get_accounts(f.company, "Liability")
	shown = section("Liability", "Credit", show_zero=True)
	if all_accounts:
		if not shown or len(shown) != len(all_accounts) + 2 or shown[-1] != {}:
			raise UnsupportedNativeResult("Invalid expanded liability section")
		for row in shown[:-1]:
			if not isinstance(row, dict):
				raise UnsupportedNativeResult("Invalid expanded liability row")
			for key in (*keys, "opening_balance", "total"):
				try:
					value = Decimal(str(row[key]))
				except (KeyError, InvalidOperation, ValueError):
					raise UnsupportedNativeResult("Invalid expanded liability amount") from None
				if not value.is_finite() or value != 0:
					raise UnsupportedNativeResult("Expanded liability contains a nonzero amount")
		_verify_unrounded_liability(all_accounts, periods, f, native)
		total = shown[-2]
	else:
		if shown not in (None, []):
			raise UnsupportedNativeResult("Liability section exists without liability accounts")
		label = "'" + _("Total {0} ({1})").format(_("Liability"), _("Credit")) + "'"
		total = {"account": label, "opening_balance": 0, **dict.fromkeys(keys, 0)}
	new_rows = rows[: len(asset)] + [total, {}] + rows[len(asset) :]
	return (columns, new_rows, *result[2:])


def _verify_unrounded_liability(all_accounts, periods, filters, native):
	accounts, by_name, _ = native.filter_accounts(all_accounts)
	entries = {}
	roots = frappe.get_all(
		"Account", filters={"root_type": "Liability"}, fields=["parent_account", "lft", "rgt"]
	)
	for root in roots:
		if not root.parent_account:
			native.set_gl_entries_by_account(
				filters.company,
				None,
				periods[-1].to_date,
				filters,
				entries,
				root.lft,
				root.rgt,
				root_type="Liability",
				ignore_closing_entries=False,
			)
	native.calculate_values(by_name, entries, periods, filters.accumulated_values, False)
	native.accumulate_values_into_parents(accounts, by_name, periods)
	for account in accounts:
		for key in ("opening_balance", *(p.key for p in periods)):
			try:
				value = Decimal(str(account.get(key, 0)))
			except (InvalidOperation, ValueError):
				raise UnsupportedNativeResult("Invalid unrounded liability amount") from None
			if not value.is_finite() or value != 0:
				raise UnsupportedNativeResult("Unrounded liability contains a nonzero amount")
