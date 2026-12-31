"""Configured company Balance Sheet regression tests on the disposable worker."""

import json
import os
import unittest

import frappe
from frappe import _

from hamers_item_coding.eiva_cfo_reporting.balance_sheet import execute
from hamers_item_coding.eiva_cfo_reporting.s02_native_profit import require_disposable_site
from hamers_item_coding.eiva_cfo_reporting.s09_balance_sheet import PROFILE

COMPANY = "S00 Synthetic IRR"
TEMPLATE = "Eiva Configured Company Test"
REFS = {
	"noncurrent_asset": "NCA",
	"current_asset": "CA",
	"asset": "A",
	"asset_total": "GTA",
	"noncurrent_liability": "NCL",
	"current_liability": "CL",
	"liability": "L",
	"equity": "E",
	"current_profit": "NP",
	"unclosed_profit": "UP",
	"credit_total": "GTL",
}
FILTERS = {
	"balance_sheet_view": "company_two_sided",
	"company": COMPANY,
	"comparison_year_1": "_Test Fiscal Year 2025",
	"comparison_year_2": "2026",
	"comparison_year_3": "_Test Fiscal Year 2027",
	"include_default_book_entries": 1,
}
CLOSING_VOUCHER = "ACC-PCV-2026-00002"


def make_profile():
	"""Create a synthetic fixture; never call this on an operational site."""
	require_disposable_site()
	assert frappe.local.site == "hamers.localhost" and str(frappe.conf.db_port) == "13317"
	assert not frappe.db.exists(PROFILE, COMPANY)
	assert not frappe.db.exists("Financial Report Template", TEMPLATE)

	def account(ref, root, names=(), listed=True):
		expression = ["root_type", "=", root]
		if names:
			expression = {"and": [expression, ["name", "in" if listed else "not in", list(names)]]}
		return {
			"reference_code": ref,
			"display_name": ref,
			"data_source": "Account Data",
			"calculation_formula": json.dumps(expression),
			"balance_type": "Closing Balance",
			"reverse_sign": int(root != "Asset"),
		}

	def calc(ref, expression):
		return {
			"reference_code": ref,
			"display_name": ref,
			"data_source": "Calculated Amount",
			"calculation_formula": expression,
		}

	fixed = ("Capital Equipment - S00", "Accumulated Depreciation - S00")
	long_term = ("Secured Loans - S00",)
	template = frappe.get_doc(
		{
			"doctype": "Financial Report Template",
			"template_name": TEMPLATE,
			"report_type": "Balance Sheet",
			"rows": [
				account("NCA", "Asset", fixed),
				account("CA", "Asset", fixed, False),
				calc("A", "NCA+CA"),
				{"data_source": "Column Break"},
				account("E", "Equity"),
				account("NCL", "Liability", long_term),
				account("CL", "Liability", long_term, False),
				calc("L", "NCL+CL"),
				calc("NP", "0"),
				calc("UP", "0"),
				{"data_source": "Section Break"},
				calc("GTA", "A"),
				{"data_source": "Column Break"},
				calc("GTL", "E+L+NP+UP"),
			],
		}
	).insert()
	profile = frappe.get_doc(
		{
			"doctype": PROFILE,
			"company": COMPANY,
			"enabled": 1,
			"report_template": template.name,
			**REFS,
		}
	).insert()
	return template, profile


@unittest.skipUnless(os.environ.get("EIVA_COMPANY_TEST") == "1", "requires disposable worker opt-in")
class CompanyBalanceSheetTests(unittest.TestCase):
	def test_company_closing_baseline_against_native(self):
		require_disposable_site()
		self.assertEqual(frappe.local.site, "hamers.localhost")
		self.assertEqual(str(frappe.conf.db_port), "13317")
		user, language = frappe.session.user, frappe.local.lang
		frappe.set_user("Administrator")
		frappe.local.lang = "en"
		frappe.db.savepoint("eiva_company_closing_baseline")
		try:
			voucher = frappe.get_doc("Period Closing Voucher", CLOSING_VOUCHER)
			self.assertEqual((voucher.company, voucher.docstatus), (COMPANY, 1))
			make_profile()
			years = ("2026", "_Test Fiscal Year 2027")
			self._assert_closing_baseline(years, [(51075, 25000, 26075, 0, 0), (51275, 25000, 26275, 0, 0)])
			center = frappe.db.get_value("Company", COMPANY, "cost_center")
			frappe.get_doc(
				{
					"doctype": "Journal Entry",
					"voucher_type": "Journal Entry",
					"company": COMPANY,
					"posting_date": "2027-10-04",
					"accounts": [
						{
							"account": "Administrative Expenses - S00",
							"debit_in_account_currency": 200,
							"cost_center": center,
						},
						{"account": "Cash - S00", "credit_in_account_currency": 200, "cost_center": center},
					],
				}
			).insert().submit()
			self._assert_closing_baseline(
				years, [(51075, 25000, 26075, 0, 0), (51075, 25000, 26275, -200, 0)]
			)
			voucher.cancel()
			self.assertEqual(voucher.docstatus, 2)
			self._assert_closing_baseline(
				years, [(51075, 25000, 26000, 75, 0), (51075, 25000, 26200, -200, 75)]
			)
		finally:
			frappe.db.rollback(save_point="eiva_company_closing_baseline")
			frappe.set_user(user)
			frappe.local.lang = language
		self.assertEqual(frappe.db.get_value("Period Closing Voucher", CLOSING_VOUCHER, "docstatus"), 1)
		self.assertFalse(frappe.db.exists(PROFILE, COMPANY))

	def _assert_closing_baseline(self, years, expected):
		filters = {
			**FILTERS,
			"comparison_year_1": years[0],
			"comparison_year_2": years[1],
			"comparison_year_3": "",
		}
		report = execute(filters)[1]
		for index, (year, amounts) in enumerate(zip(years, expected, strict=True)):
			with self.subTest(year=year, expected=amounts):
				asset, liabilities, equity, current_profit, unclosed_profit = amounts
				expected_values = (*amounts, asset)
				self.assertEqual(_native_closing_values(year), expected_values)
				credit = {
					row["credit_label"]: row[f"credit_{index}"] for row in report if row["credit_label"]
				}
				self.assertEqual(report[-1][f"asset_{index}"], asset)
				self.assertEqual(
					[
						credit[_("Total liabilities")],
						credit[_("Equity")],
						credit[_("Current-year profit or loss")],
						credit[_("Unclosed prior-year profit or loss")],
						credit[_("Total equity and liabilities")],
					],
					[liabilities, equity, current_profit, unclosed_profit, asset],
				)
				self.assertEqual(liabilities + equity + current_profit + unclosed_profit, asset)
				self.assertEqual(report[-2][f"asset_{index}"], 0)

	def test_configured_balance_and_fail_closed_paths(self):
		require_disposable_site()
		user = frappe.session.user
		frappe.set_user("Administrator")
		frappe.db.savepoint("eiva_company_profile")
		try:
			with self.assertRaisesRegex(frappe.ValidationError, "profile"):
				execute(FILTERS)
			template, profile = make_profile()
			_, rows, *_ = execute(FILTERS)
			for side in ("asset", "credit"):
				self.assertEqual([rows[-1][f"{side}_{i}"] for i in range(3)], [1000, 51075, 51275])
			self.assertEqual(rows[-2]["asset_1"], 0)
			self.assertEqual([rows[-8]["asset_1"], rows[-7]["asset_1"]], [25000, 26075])
			self.assertEqual([rows[-7]["credit_1"], rows[-6]["credit_1"]], [10000, 15000])
			with self.assertRaises(frappe.ValidationError):
				execute({**FILTERS, "cost_center": "unsupported"})
			template.rows[0].display_name = "Changed after review"
			template.save()
			with self.assertRaisesRegex(frappe.ValidationError, "template changed"):
				execute(FILTERS)
			template.rows[1].calculation_formula = json.dumps(["root_type", "=", "Asset"])
			template.save()
			profile.save()
			with self.assertRaisesRegex(frappe.ValidationError, "coverage"):
				execute(FILTERS)
		finally:
			frappe.db.rollback(save_point="eiva_company_profile")
			frappe.set_user(user)


def _native_closing_values(year):
	from erpnext.accounts.report.balance_sheet.balance_sheet import execute as native_execute

	dates = frappe.db.get_value("Fiscal Year", year, ["year_start_date", "year_end_date"], as_dict=True)
	columns, rows, *_ = native_execute(
		frappe._dict(
			company=COMPANY,
			from_fiscal_year=year,
			to_fiscal_year=year,
			period_start_date=str(dates.year_start_date),
			period_end_date=str(dates.year_end_date),
			filter_based_on="Date Range",
			periodicity="Yearly",
			accumulated_values=1,
			selected_view="Report",
			include_default_book_entries=1,
		)
	)
	(period,) = [
		c["fieldname"] for c in columns if c["fieldtype"] == "Currency" and c["fieldname"] != "total"
	]

	def amount(label, *, allow_absent=False):
		matches = [row[period] for row in rows if row.get("account") == f"'{label}'"]
		if allow_absent and not matches:
			return 0
		(value,) = matches
		return value

	# The native report places its provisional row immediately before the
	# credit total. A valid zero-profit row can omit the account label.
	current = rows[-2]
	if current.get("account") not in (None, "'Provisional Profit / Loss (Credit)'"):
		raise AssertionError("Unexpected native provisional row")
	return (
		amount("Total Asset (Debit)"),
		amount("Total Liability (Credit)"),
		amount("Total Equity (Credit)"),
		current[period],
		amount("Unclosed Fiscal Years Profit / Loss (Credit)", allow_absent=True),
		amount("Total (Credit)"),
	)
