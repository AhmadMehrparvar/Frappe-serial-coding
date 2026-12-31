"""Company-reviewed equity accounts disclosed without changing totals."""

from decimal import Decimal, InvalidOperation

import frappe
from frappe import _

from hamers_item_coding.eiva_cfo_reporting.s02_native_profit import UnsupportedNativeResult

ACCOUNT_FIELD = "retained_earnings_accounts"
ACCOUNT_ROW = "Eiva CFO Retained Earnings Account"


def validate_retained_earnings_mapping(company, accounts):
	if not accounts:
		return
	if not all(accounts) or len(set(accounts)) != len(accounts):
		frappe.throw(_("Select each retained earnings account only once."))
	permitted = frappe.get_list(
		"Account",
		filters={
			"name": ["in", accounts],
			"company": company,
			"root_type": "Equity",
			"is_group": 0,
			"disabled": 0,
		},
		pluck="name",
		page_length=0,
	)
	if set(permitted) != set(accounts):
		frappe.throw(_("Select enabled posting accounts under Equity for this company."))


def retained_earnings_balance(accounts, coverage, equity_ref, details, period_key):
	"""Read credit-signed balances from the already verified native source."""
	selected = {row["account"]: row for row in coverage if row["account"] in accounts}
	if len(selected) != len(accounts):
		raise UnsupportedNativeResult(
			_("The reviewed retained earnings accounts do not match this company's equity coverage.")
		)
	total = Decimal(0)
	for entry in selected.values():
		sources = entry["rows"]
		if (
			entry["root_type"] != "Equity"
			or entry["status"] != "covered_once"
			or len(sources) != 1
			or sources[0]["reference"] != equity_ref
		):
			raise UnsupportedNativeResult(
				_("The reviewed retained earnings accounts do not match this company's equity coverage.")
			)
		row = details.get(equity_ref, {}).get(entry["account"])
		period = row.get_period(period_key) if row else None
		if period is None:
			raise UnsupportedNativeResult(_("A native retained earnings balance is missing."))
		try:
			closing = Decimal(str(period.closing))
		except (InvalidOperation, ValueError):
			raise UnsupportedNativeResult(_("A native retained earnings balance is invalid.")) from None
		if not closing.is_finite():
			raise UnsupportedNativeResult(_("A native retained earnings balance is invalid."))
		total += closing if sources[0]["reverse_sign"] else -closing
	return total
