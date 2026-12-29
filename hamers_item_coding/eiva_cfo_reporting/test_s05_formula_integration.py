"""Opt-in native formula checks on the disposable S00 fixture."""

import json
import os
import unittest
from unittest.mock import patch

import frappe

from hamers_item_coding.eiva_cfo_reporting.s02_native_profit import (
	UnsupportedNativeResult,
	require_disposable_site,
)
from hamers_item_coding.eiva_cfo_reporting.s05_formula_coverage import inspect_formula_inclusion


@unittest.skipUnless(
	os.environ.get("S05_DISPOSABLE_TEST") == "1", "requires explicit disposable worker opt-in"
)
class FormulaIntegrationTests(unittest.TestCase):
	def test_native_formula_inclusion(self):
		from erpnext.accounts.doctype.financial_report_template.financial_report_engine import (
			FinancialReportEngine,
		)
		from erpnext.accounts.doctype.financial_report_template.financial_report_validation import (
			CalculationFormulaValidator,
			DependencyValidator,
		)

		require_disposable_site()
		self.assertEqual(frappe.conf.db_port, 13317)
		frappe.set_user("Administrator")
		company, template, year = (
			"S00 Synthetic IRR",
			"Eiva Iranian Balance Sheet - PoC",
			"_Test Fiscal Year 2027",
		)
		before = {
			d: frappe.db.count(d)
			for d in ("Journal Entry", "GL Entry", "Financial Report Template", "Finance Book")
		}
		frappe.db.savepoint("s05_formula")

		class FixtureRow(frappe._dict):
			__hash__ = object.__hash__

		targets = {
			"Asset": {"reference": "AT", "native_total": "asset"},
			"Liability": {"reference": "CT", "native_total": "total"},
			"Equity": {"reference": "CT", "native_total": "total"},
		}

		def account(idx, ref, root, reverse=0):
			return FixtureRow(
				idx=idx,
				name=f"s05-{idx}",
				reference_code=ref,
				display_name=ref,
				data_source="Account Data",
				calculation_formula=json.dumps(["root_type", "=", root]),
				advanced_filtering=0,
				hidden_calculation=0,
				balance_type="Closing Balance",
				reverse_sign=reverse,
			)

		def formula(idx, ref, expression):
			return FixtureRow(
				idx=idx,
				name=f"s05-{idx}",
				reference_code=ref,
				display_name=ref,
				data_source="Calculated Amount",
				calculation_formula=expression,
				advanced_filtering=0,
				hidden_calculation=0,
				balance_type=None,
				reverse_sign=0,
			)

		def rows(asset_formula="A", extra=None):
			return [
				account(1, "A", "Asset"),
				account(2, "L", "Liability", 1),
				account(3, "E", "Equity", 1),
				formula(4, "AT", asset_formula),
				formula(5, "CT", "L+E"),
				*(extra or []),
			]

		def run(
			source_rows,
			selected_year=year,
			selected_company=company,
			options=None,
			target_spec=None,
			disabled=False,
		):
			original_get = frappe.get_doc
			original_template = original_get("Financial Report Template", template)
			fake = frappe._dict(
				report_type="Balance Sheet",
				rows=source_rows,
				disabled=disabled,
				check_permission=original_template.check_permission,
			)

			def get_doc(doctype, name=None, *args, **kwargs):
				if doctype == "Financial Report Template" and name == template:
					return fake
				return original_get(doctype, name, *args, **kwargs)

			with patch(
				"hamers_item_coding.eiva_cfo_reporting.s04_account_coverage.frappe.get_doc",
				side_effect=get_doc,
			):
				return inspect_formula_inclusion(
					selected_company, template, selected_year, target_spec or targets, options
				)

		def item(result, name="Cash - S00"):
			return next(a for a in result["accounts"] if a["account"] == name)

		try:
			s = frappe.get_single("Eiva CFO Reporting Settings")
			s.enabled = 1
			s.save()
			poc_targets = {
				"Asset": {"reference": "GTA", "native_total": "asset"},
				"Liability": {"reference": "GTL", "native_total": "total"},
				"Equity": {"reference": "GTL", "native_total": "total"},
			}
			poc = inspect_formula_inclusion(company, template, year, poc_targets)
			self.assertEqual(item(poc)["formula_status"], "included_once")
			self.assertEqual(item(poc)["financial_total_inclusion"], "verified")
			self.assertEqual(item(poc, "Capital Stock - S00")["financial_total_inclusion"], "not_verified")
			native_filters = frappe._dict(
				company=company,
				report_template=template,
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
			engine = FinancialReportEngine()
			context = engine._initialize_context(native_filters)
			engine.collect_financial_data(context)
			engine.process_calculations(context)
			native_rows = {
				r.row.reference_code: r.values[0] for r in context.processed_rows if r.row.reference_code
			}
			self.assertEqual(
				(native_rows["GTA"], native_rows["GTL"], native_rows["PROFIT"]), (51275, 51275, 75)
			)
			self.assertEqual(poc["native_baseline"]["current_profit"], 0)
			self.assertEqual(poc["native_baseline"]["unclosed_profit"], 0)
			omitted = item(poc, "Retained Earnings - S00")
			self.assertEqual(
				(omitted["status"], omitted["formula_status"], omitted["financial_total_inclusion"]),
				("uncovered", "not_selected", "not_verified"),
			)
			for fiscal_year, expected_total in (
				("_Test Fiscal Year 2025", 1000),
				("2026", 51075),
				(year, 51275),
			):
				result = run(rows(), fiscal_year)
				cash = item(result)
				self.assertEqual(
					(cash["status"], cash["formula_status"], cash["financial_total_inclusion"]),
					("covered_once", "included_once", "verified"),
				)
				self.assertEqual(cash["native_template_target"], cash["native_balance_sheet_target"])
				self.assertEqual(cash["native_template_target"], expected_total)
				self.assertEqual(item(result, "Secured Loans - S00")["financial_total_inclusion"], "verified")
				self.assertEqual(
					item(result, "Secured Loans - S00")["native_template_target"], expected_total
				)
			frappe.get_doc({"doctype": "Finance Book", "finance_book_name": "S05 Test Book"}).insert()
			self.assertEqual(
				item(
					run(rows(), options={"finance_book": "S05 Test Book", "include_default_book_entries": 1})
				)["financial_total_inclusion"],
				"verified",
			)
			other = run(rows(), selected_company="_Test Company")
			self.assertTrue(
				all(
					a["company"] == "_Test Company" and a["account"] != "Cash - S00"
					for a in other["accounts"]
				)
			)
			self.assertIsNone(other["native_baseline"])
			for expression, expected in (
				("0", "not_in_final_total"),
				("A+A", "repeated"),
				("A-A", "cancelled"),
				("A+A-A", "included_once"),
				("-A", "unexpected_sign"),
				("abs(A)", "ambiguous"),
				("A+MISSING", "ambiguous"),
			):
				with self.subTest(expression=expression):
					out = item(run(rows(expression)))
					self.assertEqual(out["formula_status"], expected)
					if expression == "A+A-A":
						self.assertEqual(out["financial_total_inclusion"], "verified")
					elif expected != "included_once":
						self.assertEqual(out["financial_total_inclusion"], "not_verified")
			nested = rows("SUB", [formula(6, "SUB", "A")])
			nested[0].hidden_calculation = 1
			self.assertEqual(item(run(nested))["financial_total_inclusion"], "verified")
			zero_dependency = rows("A+ZERO", [formula(6, "ZERO", "0")])
			self.assertEqual(item(run(zero_dependency))["financial_total_inclusion"], "verified")
			hidden_target = rows()
			hidden_target[3].hidden_calculation = 1
			self.assertEqual(item(run(hidden_target))["formula_reason"], "hidden_target_not_verified")
			empty_target = rows(extra=[formula(6, "LT", "L")])
			empty_target[-1].hide_when_empty = 1
			separate_targets = {**targets, "Liability": {"reference": "LT", "native_total": "liability"}}
			empty = run(empty_target, "_Test Fiscal Year 2025", target_spec=separate_targets)
			self.assertEqual(
				item(empty, "Secured Loans - S00")["formula_reason"],
				"empty_target_hidden_by_native_formatter",
			)
			with self.assertRaisesRegex(UnsupportedNativeResult, "Disabled"):
				run(rows(), disabled=True)
			unrelated_cycle = rows(extra=[formula(6, "U", "V"), formula(7, "V", "U")])
			self.assertEqual(
				item(run(unrelated_cycle))["formula_reason"], "native_dependency_validation_failed"
			)
			cycle = rows("SUB", [formula(6, "SUB", "AT")])
			self.assertEqual(item(run(cycle))["formula_reason"], "cyclic_formula_reference")
			self.assertTrue(DependencyValidator(frappe._dict(rows=cycle)).validate().issues)
			self.assertTrue(
				CalculationFormulaValidator({"A"}).validate(formula(9, "BAD", "A+MISSING")).issues
			)
			overlap = rows("A+CASH", [account(6, "CASH", "Asset")])
			overlap[-1].calculation_formula = json.dumps(["name", "=", "Cash - S00"])
			self.assertEqual(item(run(overlap))["formula_status"], "overlapping_sources")
			parent = account(7, "PARENT", "Asset")
			parent.calculation_formula = json.dumps(["parent_account", "=", "Cash In Hand - S00"])
			direct = account(8, "DIRECT", "Asset")
			direct.calculation_formula = json.dumps(["name", "=", "Cash - S00"])
			parent_case = rows("A+PARENT+DIRECT", [parent, direct])
			parent_case[0].calculation_formula = json.dumps(
				{"and": [["root_type", "=", "Asset"], ["name", "!=", "Cash - S00"]]}
			)
			self.assertEqual(item(run(parent_case))["formula_status"], "overlapping_sources")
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

			journal("Depreciation - S00", "Accumulated Depreciation - S00", 10, "Depreciation Entry")
			journal("Short-term Investments - S00", "Cash - S00", 12)
			journal("Cash - S00", "Short-term Investments - S00", 12)
			depr = item(run(rows()), "Accumulated Depreciation - S00")
			self.assertEqual(
				(
					depr["native_balance_sheet_amount"],
					depr["formula_status"],
					depr["financial_total_inclusion"],
				),
				(-10, "included_once", "verified"),
			)
			self.assertEqual(depr["native_template_target"], 51265)
			zero = item(run(rows()), "Short-term Investments - S00")
			self.assertEqual(
				(zero["closing_debit_minus_credit"], zero["financial_total_inclusion"]), (0, "verified")
			)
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
			self.assertEqual(
				item(run(rows()), "Secured Loans - S00")["formula_reason"], "native_total_mismatch"
			)
			profit_rows = rows()
			profit_rows[4].calculation_formula = "L+E-EXP"
			profit_rows.append(account(7, "EXP", "Expense"))
			profit_case = item(run(profit_rows), "Secured Loans - S00")
			self.assertEqual(profit_case["financial_total_inclusion"], "not_verified")
			self.assertEqual(profit_case["formula_reason"], "special_or_empty_source_not_verified")
			frappe.get_doc("Period Closing Voucher", "ACC-PCV-2026-00002").cancel()
			unclosed = run(profit_rows)
			self.assertEqual(unclosed["native_baseline"]["unclosed_profit"], 75)
			self.assertEqual(unclosed["native_baseline"]["current_profit"], -10)
			self.assertEqual(
				item(unclosed, "Secured Loans - S00")["financial_total_inclusion"], "not_verified"
			)
			with self.assertRaises(UnsupportedNativeResult):
				inspect_formula_inclusion(company, template, year, targets, {"cost_center": "unsupported"})
			try:
				frappe.set_user("Guest")
				with self.assertRaises(frappe.PermissionError):
					inspect_formula_inclusion(company, template, year, targets)
			finally:
				frappe.set_user("Administrator")
			users = frappe.get_all("User", filters={"enabled": 1, "user_type": "System User"}, pluck="name")
			unprivileged = [
				user
				for user in users
				if user not in {"Administrator", "Guest"}
				and not frappe.has_permission("GL Entry", "read", user=user)
			]
			if unprivileged:
				try:
					frappe.set_user(unprivileged[0])
					with self.assertRaises(frappe.PermissionError) as denied:
						inspect_formula_inclusion(company, template, year, targets)
					self.assertNotIn("Cash - S00", str(denied.exception))
				finally:
					frappe.set_user("Administrator")
		finally:
			frappe.db.rollback(save_point="s05_formula")
		self.assertEqual(before, {d: frappe.db.count(d) for d in before})
		self.assertEqual(frappe.db.get_value("Period Closing Voucher", "ACC-PCV-2026-00002", "docstatus"), 1)
