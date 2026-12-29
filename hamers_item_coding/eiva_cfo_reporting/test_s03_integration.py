"""Opt-in transaction-rollback integration test for the marked S00 worker."""

import os
import unittest

import frappe

from hamers_item_coding.eiva_cfo_reporting.s02_native_profit import (
	UnsupportedNativeResult,
	parse_native_result,
	require_disposable_site,
)
from hamers_item_coding.eiva_cfo_reporting.s03_fiscal_comparison import compare_fiscal_years


@unittest.skipUnless(
	os.environ.get("S03_DISPOSABLE_TEST") == "1", "requires explicit disposable worker opt-in"
)
class FiscalComparisonIntegrationTests(unittest.TestCase):
	def test_annual_comparison_against_native(self):
		from erpnext.accounts.report.balance_sheet import balance_sheet

		require_disposable_site()
		self.assertEqual(frappe.conf.db_port, 13317)
		frappe.set_user("Administrator")
		company = "S00 Synthetic IRR"
		years = ["2026", "_Test Fiscal Year 2027"]
		fields = ("current_profit", "unclosed_profit", "equity", "asset", "liability", "total")
		original_language = frappe.local.lang
		before = {
			doctype: frappe.db.count(doctype)
			for doctype in ("GL Entry", "Journal Entry", "Period Closing Voucher", "Finance Book")
		}
		frappe.db.savepoint("s03_fiscal_comparison")

		def check(expected):
			for language in ("en", "fa"):
				frappe.local.lang = language
				rows = compare_fiscal_years(company, years)
				self.assertEqual(rows, compare_fiscal_years(company, years))
				for row, values in zip(rows, expected, strict=True):
					filters = frappe._dict(
						company=company,
						from_fiscal_year=row["fiscal_year"],
						to_fiscal_year=row["fiscal_year"],
						period_start_date=row["start_date"],
						period_end_date=row["as_of_date"],
						filter_based_on="Date Range",
						periodicity="Yearly",
						accumulated_values=1,
						selected_view="Report",
						include_default_book_entries=1,
					)
					native = parse_native_result(balance_sheet.execute(filters))
					key = native["periods"][0]
					self.assertEqual(tuple(row[f] for f in fields), values)
					self.assertEqual(tuple(row[f] for f in fields), tuple(native[f][key] for f in fields))

		try:
			settings = frappe.get_single("Eiva CFO Reporting Settings")
			settings.enabled = 1
			settings.save()
			check([(0, 0, 26075, 51075, 25000, 51075), (0, 0, 26275, 51275, 25000, 51275)])
			baseline = compare_fiscal_years(company, years)
			for book in ("S03 Test Book A", "S03 Test Book B"):
				frappe.get_doc({"doctype": "Finance Book", "finance_book_name": book}).insert()
				actual = compare_fiscal_years(
					company, years, {"finance_book": book, "include_default_book_entries": 1}
				)
				self.assertEqual(actual, baseline)
			frappe.get_doc("Period Closing Voucher", "ACC-PCV-2026-00002").cancel()
			center = frappe.db.get_value("Company", company, "cost_center")
			journal = frappe.get_doc(
				{
					"doctype": "Journal Entry",
					"voucher_type": "Journal Entry",
					"company": company,
					"posting_date": "2027-10-01",
					"user_remark": "S03 rollback loss",
					"accounts": [
						{
							"account": "Administrative Expenses - S00",
							"debit_in_account_currency": 200,
							"cost_center": center,
						},
						{"account": "Cash - S00", "credit_in_account_currency": 200, "cost_center": center},
					],
				}
			)
			journal.insert()
			journal.submit()
			check([(75, 0, 26000, 51075, 25000, 51075), (-200, 75, 26200, 51075, 25000, 51075)])
			book_journal = frappe.get_doc(
				{
					"doctype": "Journal Entry",
					"voucher_type": "Journal Entry",
					"company": company,
					"posting_date": "2027-10-02",
					"finance_book": "S03 Test Book A",
					"accounts": [
						{
							"account": "Administrative Expenses - S00",
							"debit_in_account_currency": 10,
							"cost_center": center,
						},
						{"account": "Cash - S00", "credit_in_account_currency": 10, "cost_center": center},
					],
				}
			)
			book_journal.insert()
			book_journal.submit()
			book_a = compare_fiscal_years(company, years, {"finance_book": "S03 Test Book A"})
			book_b = compare_fiscal_years(company, years, {"finance_book": "S03 Test Book B"})
			self.assertEqual(book_a[1]["current_profit"], -210)
			self.assertEqual(book_b[1]["current_profit"], -200)
			with self.assertRaisesRegex(UnsupportedNativeResult, "Missing required native totals"):
				compare_fiscal_years(company, ["_Test Fiscal Year 2025", *years])
		finally:
			frappe.db.rollback(save_point="s03_fiscal_comparison")
			frappe.local.lang = original_language
		self.assertEqual(before, {doctype: frappe.db.count(doctype) for doctype in before})
		self.assertEqual(frappe.db.get_value("Period Closing Voucher", "ACC-PCV-2026-00002", "docstatus"), 1)
