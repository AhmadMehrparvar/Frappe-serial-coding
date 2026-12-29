"""Opt-in transaction-rollback integration test for the marked S00 worker."""

import os
import unittest
from unittest.mock import patch

import frappe

from hamers_item_coding.eiva_cfo_reporting.s02_native_profit import (
	UnsupportedNativeResult,
	execute_isolated,
	parse_native_result,
	require_disposable_site,
)
from hamers_item_coding.eiva_cfo_reporting.s03_fiscal_comparison import compare_fiscal_years
from hamers_item_coding.eiva_cfo_reporting.s03_zero_liability import restore_verified_liability_total


@unittest.skipUnless(
	os.environ.get("S03_DISPOSABLE_TEST") == "1", "requires explicit disposable worker opt-in"
)
class FiscalComparisonIntegrationTests(unittest.TestCase):
	def test_annual_comparison_against_native(self):
		from erpnext.accounts.report import financial_statements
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

		def check(expected, selected_years=None, options=None):
			selected_years = selected_years or years
			for language in ("en", "fa"):
				frappe.local.lang = language
				rows = compare_fiscal_years(company, selected_years, options)
				self.assertEqual(rows, compare_fiscal_years(company, selected_years, options))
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
					filters.update(options or {})
					if row["fiscal_year"] == "_Test Fiscal Year 2025":
						filters.show_zero_values = 1
					native = parse_native_result(balance_sheet.execute(filters))
					key = native["periods"][0]
					self.assertEqual(tuple(row[f] for f in fields), values)
					self.assertEqual(tuple(row[f] for f in fields), tuple(native[f][key] for f in fields))

		try:
			settings = frappe.get_single("Eiva CFO Reporting Settings")
			settings.enabled = 1
			settings.save()
			f = frappe._dict(
				company=company,
				from_fiscal_year="_Test Fiscal Year 2025",
				to_fiscal_year="_Test Fiscal Year 2025",
				period_start_date="2025-01-01",
				period_end_date="2025-12-31",
				filter_based_on="Date Range",
				periodicity="Yearly",
				accumulated_values=1,
				selected_view="Report",
				include_default_book_entries=1,
			)
			original = balance_sheet.execute(f)
			f.period_start_date = "2025-01-01"
			broken = (original[0], original[1][1:], *original[2:])
			with self.assertRaises(UnsupportedNativeResult):
				restore_verified_liability_total(broken, f)
			with self.assertRaises(UnsupportedNativeResult):
				restore_verified_liability_total((original[0], [], *original[2:]), f)
			get_accounts = financial_statements.get_accounts
			with patch.object(
				financial_statements,
				"get_accounts",
				side_effect=lambda company_name, root: (
					[] if root == "Liability" else get_accounts(company_name, root)
				),
			):
				no_accounts = parse_native_result(restore_verified_liability_total(original, f))
				self.assertEqual(no_accounts["liability"]["dec_2025"], 0)
			with (
				patch(
					"hamers_item_coding.eiva_cfo_reporting.desktop_trial_balance.require_reporting",
					side_effect=frappe.PermissionError,
				),
				patch.object(balance_sheet, "execute") as denied_execute,
			):
				with self.assertRaises(frappe.PermissionError):
					execute_isolated(dict(f))
				denied_execute.assert_not_called()
			with self.assertRaises(UnsupportedNativeResult):
				execute_isolated(dict(f) | {"cost_center": "unsupported"})
			try:
				frappe.set_user("Guest")
				with self.assertRaises(frappe.PermissionError):
					execute_isolated(dict(f))
			finally:
				frappe.set_user("Administrator")
			check(
				[
					(0, 0, 1000, 1000, 0, 1000),
					(0, 0, 26075, 51075, 25000, 51075),
					(0, 0, 26275, 51275, 25000, 51275),
				],
				["_Test Fiscal Year 2025", *years],
			)
			check([(0, 0, 26075, 51075, 25000, 51075), (0, 0, 26275, 51275, 25000, 51275)])
			frappe.local.lang = "en"
			f_2026 = frappe._dict(
				dict(f)
				| {
					"from_fiscal_year": "2026",
					"to_fiscal_year": "2026",
					"period_start_date": "2026-01-01",
					"period_end_date": "2026-12-31",
				}
			)
			native_2026 = balance_sheet.execute(f_2026)
			index = next(
				i
				for i, row in enumerate(native_2026[1])
				if row.get("account") == "'Total Liability (Credit)'"
			)
			broken_2026 = (
				native_2026[0],
				native_2026[1][:index] + native_2026[1][index + 2 :],
				*native_2026[2:],
			)
			with self.assertRaisesRegex(UnsupportedNativeResult, "despite a native liability section"):
				restore_verified_liability_total(broken_2026, f_2026)
			baseline = compare_fiscal_years(company, years)
			for book in ("S03 Test Book A", "S03 Test Book B"):
				frappe.get_doc({"doctype": "Finance Book", "finance_book_name": book}).insert()
				actual = compare_fiscal_years(
					company, years, {"finance_book": book, "include_default_book_entries": 1}
				)
				self.assertEqual(actual, baseline)
			check(
				[
					(0, 0, 1000, 1000, 0, 1000),
					(0, 0, 26075, 51075, 25000, 51075),
					(0, 0, 26275, 51275, 25000, 51275),
				],
				["_Test Fiscal Year 2025", *years],
				{"finance_book": "S03 Test Book A", "include_default_book_entries": 1},
			)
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
			check(
				[
					(0, 0, 1000, 1000, 0, 1000),
					(75, 0, 26000, 51075, 25000, 51075),
					(-200, 75, 26200, 51075, 25000, 51075),
				],
				["_Test Fiscal Year 2025", *years],
			)
			frappe.get_doc("Period Closing Voucher", "ACC-PCV-2026-00001").cancel()
			for reverse in (False, True):
				cash = {"account": "Cash - S00", "cost_center": center}
				liability = {"account": "Accrued Expenses - S00", "cost_center": center}
				cash["credit_in_account_currency" if reverse else "debit_in_account_currency"] = 10
				liability["debit_in_account_currency" if reverse else "credit_in_account_currency"] = 10
				voucher = frappe.get_doc(
					{
						"doctype": "Journal Entry",
						"voucher_type": "Journal Entry",
						"company": company,
						"posting_date": "2025-11-01",
						"accounts": [cash, liability],
					}
				)
				voucher.insert()
				voucher.submit()
				expected = (
					0,
					0,
					1000,
					1000 if reverse else 1010,
					0 if reverse else 10,
					1000 if reverse else 1010,
				)
				check([expected], ["_Test Fiscal Year 2025"])
		finally:
			frappe.db.rollback(save_point="s03_fiscal_comparison")
			frappe.local.lang = original_language
		self.assertEqual(before, {doctype: frappe.db.count(doctype) for doctype in before})
		self.assertEqual(frappe.db.get_value("Period Closing Voucher", "ACC-PCV-2026-00002", "docstatus"), 1)
		self.assertEqual(frappe.db.get_value("Period Closing Voucher", "ACC-PCV-2026-00001", "docstatus"), 1)
