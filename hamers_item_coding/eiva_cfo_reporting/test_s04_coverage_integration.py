"""Opt-in coverage tests using the marked, disposable S00 worker."""

import json
import os
import unittest
from collections import Counter
from dataclasses import replace
from unittest.mock import patch

import frappe

from hamers_item_coding.eiva_cfo_reporting.s02_native_profit import (
	UnsupportedNativeResult,
	require_disposable_site,
)
from hamers_item_coding.eiva_cfo_reporting.s04_account_coverage import inspect_coverage


@unittest.skipUnless(
	os.environ.get("S04_DISPOSABLE_TEST") == "1", "requires explicit disposable worker opt-in"
)
class CoverageIntegrationTests(unittest.TestCase):
	def test_native_coverage_and_balance_cases(self):
		from erpnext.accounts.doctype.financial_report_template.financial_report_engine import DataCollector
		from erpnext.accounts.report.financial_statements import build_period_list

		from hamers_item_coding.eiva_cfo_reporting.desktop_trial_balance import _company_accounts
		from hamers_item_coding.eiva_cfo_reporting.s03_fiscal_comparison import compare_fiscal_years
		from hamers_item_coding.eiva_cfo_reporting.semantic_levels import AccountLevel

		require_disposable_site()
		self.assertEqual(frappe.conf.db_port, 13317)
		frappe.set_user("Administrator")
		company, template_name, year = (
			"S00 Synthetic IRR",
			"Eiva Iranian Balance Sheet - PoC",
			"_Test Fiscal Year 2027",
		)
		before = {
			doctype: frappe.db.count(doctype)
			for doctype in ("GL Entry", "Journal Entry", "Financial Report Template")
		}
		frappe.db.savepoint("s04_coverage")

		def account_row(idx, ref, formula, source="Account Data"):
			return frappe._dict(
				idx=idx,
				name=f"test-row-{idx}",
				reference_code=ref,
				display_name=ref,
				data_source=source,
				calculation_formula=json.dumps(formula) if formula is not None else None,
				advanced_filtering=1,
				hidden_calculation=0,
				balance_type="Closing Balance",
				reverse_sign=0,
			)

		def run(rows, scope_company=company):
			original_get = frappe.get_doc
			actual_template = original_get("Financial Report Template", template_name)
			fake = frappe._dict(
				report_type="Balance Sheet", rows=rows, check_permission=actual_template.check_permission
			)

			def get_doc(doctype, name=None, *args, **kwargs):
				if doctype == "Financial Report Template" and name == template_name:
					return fake
				return original_get(doctype, name, *args, **kwargs)

			with patch(
				"hamers_item_coding.eiva_cfo_reporting.s04_account_coverage.frappe.get_doc",
				side_effect=get_doc,
			):
				return inspect_coverage(scope_company, template_name, year)

		def by_name(report):
			return {row["account"]: row for row in report["accounts"]}

		try:
			settings = frappe.get_single("Eiva CFO Reporting Settings")
			settings.enabled = 1
			settings.save()
			poc = inspect_coverage(company, template_name, "2026")
			self.assertEqual(
				Counter(a["status"] for a in poc["accounts"]), {"covered_once": 5, "uncovered": 32}
			)
			self.assertEqual(by_name(poc)["Retained Earnings - S00"]["native_balance_sheet_amount"], 75)
			all_roots = ["root_type", "in", ["Asset", "Liability", "Equity"]]
			parent = account_row(1, "PARENT", ["parent_account", "=", "Cash In Hand - S00"])
			direct = account_row(2, "DIRECT", ["name", "=", "Cash - S00"])
			self.assertEqual(
				[x.name for x in DataCollector._parse_account_filter(company, parent)], ["Cash - S00"]
			)
			self.assertEqual(
				[x.name for x in DataCollector._parse_account_filter(company, direct)], ["Cash - S00"]
			)
			self.assertEqual(DataCollector.get_filtered_accounts(company, [parent, direct]), ["Cash - S00"])
			center = frappe.db.get_value("Company", company, "cost_center")

			def journal(debit, credit, amount, voucher_type="Journal Entry"):
				doc = frappe.get_doc(
					{
						"doctype": "Journal Entry",
						"voucher_type": voucher_type,
						"company": company,
						"posting_date": "2027-10-04",
						"accounts": [
							{"account": debit, "debit_in_account_currency": amount, "cost_center": center},
							{"account": credit, "credit_in_account_currency": amount, "cost_center": center},
						],
					}
				)
				doc.insert()
				doc.submit()

			journal("Prepaid Expenses - S00", "Capital Stock - S00", 7)
			journal("Depreciation - S00", "Accumulated Depreciation - S00", 10, "Depreciation Entry")
			journal("Short-term Investments - S00", "Cash - S00", 12)
			journal("Cash - S00", "Short-term Investments - S00", 12)
			complete = run(
				[account_row(1, "ALL", all_roots), account_row(2, "SUB", "ALL", "Calculated Amount")]
			)
			self.assertEqual(Counter(a["status"] for a in complete["accounts"]), {"covered_once": 37})
			self.assertEqual(complete["assurance"], "account_selection_only")
			self.assertTrue(
				all(a["financial_total_inclusion"] == "not_verified" for a in complete["accounts"])
			)
			items = by_name(complete)
			self.assertEqual(items["Accumulated Depreciation - S00"]["native_balance_sheet_amount"], -10)
			self.assertEqual(items["Prepaid Expenses - S00"]["native_balance_sheet_amount"], 7)
			self.assertEqual(items["Short-term Investments - S00"]["native_balance_sheet_amount"], 0)
			turnover = frappe.get_all(
				"GL Entry",
				filters={
					"company": company,
					"account": "Short-term Investments - S00",
					"posting_date": "2027-10-04",
					"is_cancelled": 0,
				},
				fields=["debit", "credit"],
			)
			self.assertEqual((sum(r.debit for r in turnover), sum(r.credit for r in turnover)), (12, 12))
			self.assertEqual(items["Payroll Payable - S00"]["native_balance_sheet_amount"], 0)
			self.assertEqual(items["Cash - S00"]["semantic_mapping"], "missing")
			nodes, labels, currency = _company_accounts(company)
			nodes["Cash - S00"] = replace(nodes["Cash - S00"], level=AccountLevel.GENERAL)
			nodes["Cash In Hand - S00"] = replace(nodes["Cash In Hand - S00"], level=AccountLevel.GENERAL)
			with patch(
				"hamers_item_coding.eiva_cfo_reporting.s04_account_coverage._company_accounts",
				return_value=(nodes, labels, currency),
			):
				mapping_case = by_name(run([account_row(1, "ALL", all_roots)]))["Cash - S00"]
			self.assertEqual(mapping_case["semantic_mapping"], "ambiguous")
			self.assertEqual(mapping_case["status"], "covered_once")
			native = compare_fiscal_years(company, [year])[0]
			self.assertEqual(native["asset"], 51272)
			self.assertEqual(
				sum(
					r["native_balance_sheet_amount"]
					for r in complete["accounts"]
					if r["root_type"] == "Asset"
				),
				native["asset"],
			)
			for root, field in (("Liability", "liability"), ("Equity", "equity")):
				self.assertEqual(
					sum(
						r["native_balance_sheet_amount"]
						for r in complete["accounts"]
						if r["root_type"] == root
					),
					native[field],
				)
			self.assertEqual(
				native["asset"],
				native["liability"] + native["equity"] + native["current_profit"] + native["unclosed_profit"],
			)
			omission = run(
				[account_row(1, "ALL", {"and": [all_roots, ["name", "!=", "Prepaid Expenses - S00"]]})]
			)
			self.assertEqual(by_name(omission)["Prepaid Expenses - S00"]["status"], "uncovered")
			self.assertEqual(by_name(omission)["Prepaid Expenses - S00"]["native_balance_sheet_amount"], 7)
			base = account_row(3, "BASE", {"and": [all_roots, ["name", "!=", "Cash - S00"]]})
			parent_overlap = by_name(run([base, parent, direct]))["Cash - S00"]
			self.assertEqual(parent_overlap["status"], "overlap")
			self.assertEqual({row["reference"] for row in parent_overlap["rows"]}, {"PARENT", "DIRECT"})
			native_filters = frappe._dict(
				company=company,
				from_fiscal_year=year,
				to_fiscal_year=year,
				period_start_date="2027-01-01",
				period_end_date="2027-12-31",
				filter_based_on="Date Range",
				periodicity="Yearly",
				selected_view="Report",
				accumulated_values=1,
				include_default_book_entries=1,
			)
			collector = DataCollector(native_filters, build_period_list(native_filters))
			collector.add_account_request(parent)
			collector.add_account_request(direct)
			summary = collector.collect_all_data()["summary"]
			self.assertEqual(summary["PARENT"], summary["DIRECT"])
			self.assertEqual(summary["PARENT"][0], parent_overlap["closing_debit_minus_credit"])
			two = by_name(run([account_row(1, "ALL", all_roots), direct]))["Cash - S00"]
			self.assertEqual(two["status"], "overlap")
			direct.hidden_calculation = 1
			hidden = by_name(run([account_row(1, "ALL", all_roots), direct]))["Cash - S00"]
			self.assertEqual(hidden["status"], "overlap")
			self.assertTrue(any(row["hidden"] for row in hidden["rows"]))
			direct.hidden_calculation = 0
			equipment = account_row(4, "EQUIPMENT", ["name", "=", "Capital Equipment - S00"])
			dup = by_name(run([account_row(1, "ALL", all_roots), equipment]))["Capital Equipment - S00"]
			self.assertEqual((dup["status"], dup["native_balance_sheet_amount"]), ("overlap", 25000))
			other = run([account_row(1, "CASH", ["account_name", "=", "Cash"])], "_Test Company")
			self.assertTrue(
				all(
					row["company"] == "_Test Company" and row["account"] != "Cash - S00"
					for row in other["accounts"]
				)
			)
			self.assertEqual(by_name(other)["Cash - _TC"]["status"], "covered_once")
			amb = run(
				[
					account_row(1, "UNKNOWN", ["account_name", "=", "Cash"]),
					account_row(2, "API", "method", "Custom API"),
				]
			)
			self.assertTrue(all(row["status"] == "ambiguous" for row in amb["accounts"]))
			invalid = run([account_row(1, "BAD", ["unknown_field", "=", "x"])])
			self.assertTrue(all(row["status"] == "ambiguous" for row in invalid["accounts"]))
			null_filter = run(
				[account_row(1, "BAD", {"or": [["name", "=", None], ["name", "=", "Cash - S00"]]})]
			)
			self.assertTrue(all(row["status"] == "ambiguous" for row in null_filter["accounts"]))
			with self.assertRaises(UnsupportedNativeResult):
				inspect_coverage(company, template_name, year, {"cost_center": "not supported"})
			with (
				patch(
					"hamers_item_coding.eiva_cfo_reporting.s04_account_coverage.require_reporting",
					side_effect=frappe.PermissionError("restricted"),
				),
				patch(
					"hamers_item_coding.eiva_cfo_reporting.s04_account_coverage._native_balances"
				) as amounts,
			):
				with self.assertRaises(frappe.PermissionError):
					inspect_coverage(company, template_name, year)
				amounts.assert_not_called()
			try:
				frappe.set_user("Guest")
				with self.assertRaises(frappe.PermissionError) as denied:
					inspect_coverage(company, template_name, year)
				self.assertNotIn("Cash - S00", str(denied.exception))
			finally:
				frappe.set_user("Administrator")
		finally:
			frappe.db.rollback(save_point="s04_coverage")
		self.assertEqual(before, {doctype: frappe.db.count(doctype) for doctype in before})
