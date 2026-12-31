"""Opt-in end-to-end native template and profit bridge test."""

import json
import os
import unittest
from decimal import Decimal
from unittest.mock import Mock, patch

import frappe

from hamers_item_coding.eiva_cfo_reporting.s02_native_profit import (
	UnsupportedNativeResult,
	require_disposable_site,
)
from hamers_item_coding.eiva_cfo_reporting.s06_two_sided import (
	_placement,
	_profit_paths,
	_source_consistency,
	_template_snapshot,
	_validate_contract,
	execute_prototype,
)


class ProfitPathTests(unittest.TestCase):
	def test_custom_api_rows_are_rejected(self):
		template = frappe._dict(
			rows=[frappe._dict(data_source="Column Break"), frappe._dict(data_source="Custom API")]
		)
		with self.assertRaisesRegex(UnsupportedNativeResult, "Custom API"):
			_validate_contract(template, {}, {})

	def test_template_snapshot_detects_formula_changes(self):
		row = frappe._dict(idx=1, reference_code="A", calculation_formula="0")
		template = frappe._dict(name="t", modified="x", disabled=0, report_type="Balance Sheet", rows=[row])
		before = _template_snapshot(template)
		row.calculation_formula = "A"
		self.assertNotEqual(before, _template_snapshot(template))

	def test_native_segment_alignment_is_required(self):
		refs = {
			"asset": "A",
			"liability": "L",
			"equity": "E",
			"current_profit": "NP",
			"unclosed_profit": "UP",
			"asset_total": "GTA",
			"credit_total": "GTL",
		}

		def wrapped(ref, idx):
			return frappe._dict(row=frappe._dict(reference_code=ref, idx=idx))

		body = frappe._dict(
			index=0,
			segments=[
				frappe._dict(index=0, rows=[wrapped("A", 1)]),
				frappe._dict(
					index=1, rows=[wrapped("L", 3), wrapped("E", 4), wrapped("NP", 5), wrapped("UP", 6)]
				),
			],
		)
		totals = frappe._dict(
			index=1,
			segments=[
				frappe._dict(index=0, rows=[wrapped("GTA", 8)]),
				frappe._dict(index=1, rows=[wrapped("GTL", 10)]),
			],
		)
		organizer = frappe._dict(sections=[body, totals])
		self.assertTrue(_placement(organizer, refs))
		totals.segments[1].rows.insert(0, wrapped("BLANK", 9))
		self.assertFalse(_placement(organizer, refs))

	def test_changed_source_balance_blocks_verification(self):
		detail = Mock()
		detail.get_period.return_value = frappe._dict(closing=11)
		accounts = [
			{
				"account": "x",
				"rows": [{"reference": "A", "reverse_sign": 0}],
				"closing_debit_minus_credit": 10,
			}
		]
		self.assertFalse(_source_consistency(accounts, {"A": {"x": detail}}, [frappe._dict(key="2027")]))
		detail.get_period.return_value.closing = 10
		self.assertTrue(_source_consistency(accounts, {"A": {"x": detail}}, [frappe._dict(key="2027")]))

	def test_omitted_duplicated_cancelled_and_net_once_are_distinct(self):
		refs = {
			"asset": "A",
			"liability": "L",
			"equity": "E",
			"current_profit": "NP",
			"unclosed_profit": "UP",
			"asset_total": "GTA",
			"credit_total": "GTL",
		}
		rows = {name: frappe._dict(data_source="Account Data", reverse_sign=0) for name in ("A", "L", "E")}
		rows["GTA"] = frappe._dict(data_source="Calculated Amount", calculation_formula="A", reverse_sign=0)
		for formula, expected, coefficient in (
			("L+E+UP", "omitted", 0),
			("L+E+NP+NP+UP", "duplicated", 2),
			("L+E+NP-NP+UP", "cancelled", 0),
			("L+E+NP+NP-NP+UP", "net_once_multiple_paths", 1),
			("L+E-NP+UP", "unexpected_sign", -1),
		):
			with self.subTest(formula=formula):
				rows["GTL"] = frappe._dict(
					data_source="Calculated Amount", calculation_formula=formula, reverse_sign=0
				)
				result = _profit_paths(rows, refs)["current_profit"]
				self.assertEqual((result["status"], result["coefficient"]), (expected, coefficient))


@unittest.skipUnless(
	os.environ.get("S06_DISPOSABLE_TEST") == "1", "requires explicit disposable worker opt-in"
)
class TwoSidedIntegrationTests(unittest.TestCase):
	def test_native_profit_bridge_and_coverage(self):
		require_disposable_site()
		self.assertEqual(frappe.conf.db_port, 13317)
		frappe.set_user("Administrator")
		company = "S00 Synthetic IRR"
		name = "S06 Isolated Two-Sided Test"
		before = {
			d: frappe.db.count(d)
			for d in (
				"Journal Entry",
				"GL Entry",
				"Financial Report Template",
				"Period Closing Voucher",
				"Finance Book",
			)
		}
		self.assertFalse(frappe.db.exists("Financial Report Template", name))
		original_language = frappe.local.lang
		frappe.db.savepoint("s06_two_sided")
		refs = {
			"asset": "A",
			"liability": "L",
			"equity": "E",
			"current_profit": "NP",
			"unclosed_profit": "UP",
			"asset_total": "GTA",
			"credit_total": "GTL",
		}

		def account(ref, root, reverse=0):
			return {
				"reference_code": ref,
				"display_name": ref,
				"data_source": "Account Data",
				"calculation_formula": json.dumps(["root_type", "=", root]),
				"balance_type": "Closing Balance",
				"reverse_sign": reverse,
			}

		def calc(ref, text):
			return {
				"reference_code": ref,
				"display_name": ref,
				"data_source": "Calculated Amount",
				"calculation_formula": text,
			}

		def run(years, options=None):
			return execute_prototype(company, name, years, refs, options)["years"]

		def s09(years, options=None):
			from hamers_item_coding.eiva_cfo_reporting.balance_sheet import execute

			filters = {
				"balance_sheet_view": "two_sided",
				"company": company,
				"include_default_book_entries": 1,
			}
			filters.update({f"comparison_year_{i}": value for i, value in enumerate(years, 1)})
			filters.update(options or {})
			with (
				patch("hamers_item_coding.eiva_cfo_reporting.s09_balance_sheet.require_preview_access"),
				patch("hamers_item_coding.eiva_cfo_reporting.s09_balance_sheet.TEMPLATE", name),
			):
				return execute(filters)

		def expected(row, numbers, ready="PASS"):
			keys = ("asset", "liability", "equity", "current_profit", "unclosed_profit", "credit_total")
			self.assertEqual(tuple(row["prototype"][key] for key in keys), numbers)
			self.assertEqual(
				tuple(
					row["native"][key]
					for key in ("asset", "liability", "equity", "current_profit", "unclosed_profit", "total")
				),
				numbers,
			)
			self.assertEqual(row["prototype"]["reconciliation_difference"], 0)
			self.assertEqual(
				row["overall_readiness"],
				ready,
				msg=str(
					{
						key: row.get(key)
						for key in (
							"selection_coverage",
							"formula_inclusion",
							"native_profit_semantics",
							"reconciliation",
							"diagnostics",
						)
					}
				),
			)
			self.assertEqual(row["semantic_mapping_review"], "NOT EVALUATED")
			self.assertTrue(all(a["semantic_mapping"] == "not_evaluated" for a in row["accounts"]))
			self.assertEqual(row["native_profit_semantics"]["status"], "PASS")
			self.assertEqual(row["selection_coverage"]["status"], "PASS")
			self.assertTrue(
				any(c.get("fieldname", "").startswith("seg_1_") for c in row["presentation"]["columns"])
			)
			for column in row["presentation"]["columns"]:
				if column.get("fieldtype") == "Currency":
					prefix = "_".join(column["fieldname"].split("_")[:2])
					self.assertEqual(column.get("options"), f"{prefix}_currency")
			self.assertTrue(any(r.get("seg_1_account") == "NP" for r in row["presentation"]["rows"]))
			period_column = next(
				c["fieldname"]
				for c in row["presentation"]["columns"]
				if c.get("fieldtype") == "Currency"
				and c.get("fieldname", "").startswith("seg_1_")
				and not c["fieldname"].endswith("_total")
			)
			for reference, field in (("NP", "current_profit"), ("UP", "unclosed_profit")):
				formatted = next(
					r for r in row["presentation"]["rows"] if r.get("seg_1_account") == reference
				)
				self.assertEqual(Decimal(str(formatted[period_column])), row["prototype"][field])
			total_row = next(
				r
				for r in row["presentation"]["rows"]
				if r.get("seg_0_account") == "GTA" and r.get("seg_1_account") == "GTL"
			)
			self.assertEqual(
				Decimal(str(total_row[period_column.replace("seg_1_", "seg_0_", 1)])),
				row["prototype"]["asset_total"],
			)
			self.assertEqual(Decimal(str(total_row[period_column])), row["prototype"]["credit_total"])

		try:
			s = frappe.get_single("Eiva CFO Reporting Settings")
			s.enabled = 1
			s.save()
			template = frappe.get_doc(
				{
					"doctype": "Financial Report Template",
					"template_name": name,
					"report_type": "Balance Sheet",
					"rows": [
						account("A", "Asset"),
						{"data_source": "Column Break", "display_name": "Liabilities and equity"},
						account("L", "Liability", 1),
						account("E", "Equity", 1),
						calc("NP", "0"),
						calc("UP", "0"),
						{"data_source": "Section Break"},
						calc("GTA", "A"),
						{"data_source": "Column Break"},
						calc("GTL", "L+E+NP+UP"),
					],
				}
			)
			template.insert()
			years = ["_Test Fiscal Year 2025", "2026", "_Test Fiscal Year 2027"]
			closed = run(years)
			_, integrated, message, *_ = s09(years)
			self.assertEqual([integrated[-1][f"asset_{i}"] for i in range(3)], [1000, 51075, 51275])
			self.assertEqual([integrated[-1][f"credit_{i}"] for i in range(3)], [1000, 51075, 51275])
			self.assertIn("UNAPPROVED", message)
			for row, values in zip(
				closed,
				[
					(1000, 0, 1000, 0, 0, 1000),
					(51075, 25000, 26075, 0, 0, 51075),
					(51275, 25000, 26275, 0, 0, 51275),
				],
				strict=True,
			):
				expected(row, values)
			self.assertEqual(closed[0]["native"]["profit_row_status"]["current"], "validated_unnamed_zero")
			self.assertEqual(closed[0]["formula_inclusion"]["status"], "PASS")
			self.assertEqual(closed[2]["native"]["profit_row_status"]["unclosed"], "validated_absent_zero")
			with patch(
				"hamers_item_coding.eiva_cfo_reporting.s06_two_sided._source_consistency", return_value=False
			):
				stale = run(["_Test Fiscal Year 2027"])[0]
				self.assertEqual(stale["overall_readiness"], "NOT VERIFIED")
				self.assertEqual(stale["source_consistency"], "NOT VERIFIED")
				self.assertIsNone(stale["presentation"])
			for language in ("en", "fa"):
				frappe.local.lang = language
				expected(run(["_Test Fiscal Year 2027"])[0], (51275, 25000, 26275, 0, 0, 51275))
			frappe.local.lang = "en"
			frappe.get_doc("Period Closing Voucher", "ACC-PCV-2026-00002").cancel()
			before_close = run(["2026", "_Test Fiscal Year 2027"])
			expected(before_close[0], (51075, 25000, 26000, 75, 0, 51075))
			self.assertEqual(before_close[0]["formula_inclusion"]["status"], "NOT VERIFIED")
			self.assertEqual(before_close[0]["formula_inclusion"]["integrated_status"], "PASS")
			expected(before_close[1], (51275, 25000, 26200, 0, 75, 51275))
			self.assertEqual(
				before_close[1]["native"]["profit_row_status"], {"current": "named", "unclosed": "named"}
			)
			center = frappe.db.get_value("Company", company, "cost_center")

			def journal(debit, credit, amount, voucher_type="Journal Entry", finance_book=None):
				doc = frappe.get_doc(
					{
						"doctype": "Journal Entry",
						"voucher_type": voucher_type,
						"company": company,
						"finance_book": finance_book,
						"posting_date": "2027-10-04",
						"accounts": [
							{"account": debit, "debit_in_account_currency": amount, "cost_center": center},
							{"account": credit, "credit_in_account_currency": amount, "cost_center": center},
						],
					}
				)
				doc.insert()
				doc.submit()

			journal("Administrative Expenses - S00", "Cash - S00", 200)
			loss = run(["_Test Fiscal Year 2027"])[0]
			expected(loss, (51075, 25000, 26200, -200, 75, 51075))
			_, integrated_loss, _, *_ = s09(["_Test Fiscal Year 2027"])
			current = next(row for row in integrated_loss if "Current profit" in row.get("credit_label", ""))
			unclosed = next(
				row for row in integrated_loss if "Unclosed profit" in row.get("credit_label", "")
			)
			self.assertEqual((current["credit_0"], unclosed["credit_0"]), (-200, 75))
			self.assertEqual(
				(integrated_loss[-1]["asset_0"], integrated_loss[-1]["credit_0"]), (51075, 51075)
			)
			journal("Depreciation - S00", "Accumulated Depreciation - S00", 10, "Depreciation Entry")
			contra = run(["_Test Fiscal Year 2027"])[0]
			expected(contra, (51065, 25000, 26200, -210, 75, 51065))
			acc = next(a for a in contra["accounts"] if a["account"] == "Accumulated Depreciation - S00")
			self.assertEqual(acc["native_balance_sheet_amount"], -10)
			journal("Prepaid Expenses - S00", "Capital Stock - S00", 7)
			template.reload()
			next(r for r in template.rows if r.reference_code == "A").calculation_formula = json.dumps(
				{"and": [["root_type", "=", "Asset"], ["name", "!=", "Prepaid Expenses - S00"]]}
			)
			template.append("rows", account("PREPAID", "Asset"))
			template.rows[-1].calculation_formula = json.dumps(["name", "=", "Prepaid Expenses - S00"])
			template.save()
			omission = run(["_Test Fiscal Year 2027"])[0]
			self.assertEqual(omission["overall_readiness"], "NOT VERIFIED")
			self.assertIn("NOT VERIFIED", s09(["_Test Fiscal Year 2027"])[2])
			self.assertEqual(omission["selection_coverage"]["status"], "PASS")
			self.assertEqual(
				(omission["prototype"]["asset_total"], omission["native"]["asset"]), (51065, 51072)
			)
			self.assertEqual(omission["formula_inclusion"]["structural_counts"].get("not_in_final_total"), 1)
			prepaid = next(a for a in omission["accounts"] if a["account"] == "Prepaid Expenses - S00")
			self.assertEqual(
				(prepaid["status"], prepaid["formula_status"]), ("covered_once", "not_in_final_total")
			)
			template.reload()
			template.remove(next(r for r in template.rows if r.reference_code == "PREPAID"))
			next(r for r in template.rows if r.reference_code == "A").calculation_formula = json.dumps(
				["root_type", "=", "Asset"]
			)
			next(r for r in template.rows if r.reference_code == "GTA").calculation_formula = "A+DUP"
			template.append("rows", account("DUP", "Asset"))
			template.rows[-1].calculation_formula = json.dumps(["name", "=", "Cash - S00"])
			template.save()
			overlap = run(["_Test Fiscal Year 2027"])[0]
			self.assertEqual(overlap["overall_readiness"], "NOT VERIFIED")
			self.assertIn("NOT VERIFIED", s09(["_Test Fiscal Year 2027"])[2])
			self.assertEqual(overlap["selection_coverage"]["counts"].get("overlap"), 1)
			self.assertEqual(
				(
					overlap["prototype"]["asset_total"],
					overlap["prototype"]["credit_total"],
					overlap["prototype"]["reconciliation_difference"],
				),
				(77147, 51072, 26075),
			)
			template.reload()
			template.remove(next(r for r in template.rows if r.reference_code == "DUP"))
			next(r for r in template.rows if r.reference_code == "GTA").calculation_formula = "A+A"
			template.save()
			repeated_account = run(["_Test Fiscal Year 2027"])[0]
			self.assertEqual(repeated_account["overall_readiness"], "NOT VERIFIED")
			self.assertEqual(repeated_account["selection_coverage"]["status"], "PASS")
			self.assertGreater(
				repeated_account["formula_inclusion"]["structural_counts"].get("repeated", 0), 0
			)
			self.assertEqual(repeated_account["prototype"]["asset_total"], 102144)
			self.assertEqual(repeated_account["prototype"]["reconciliation_difference"], 51072)
			template.reload()
			next(r for r in template.rows if r.reference_code == "GTA").calculation_formula = "A"
			next(r for r in template.rows if r.reference_code == "GTL").calculation_formula = "L+E+UP"
			template.save()
			missing_profit = run(["_Test Fiscal Year 2027"])[0]
			self.assertEqual(missing_profit["overall_readiness"], "NOT VERIFIED")
			self.assertEqual(
				missing_profit["native_profit_semantics"]["paths"]["current_profit"]["status"], "omitted"
			)
			self.assertEqual(missing_profit["prototype"]["reconciliation_difference"], -210)
			template.reload()
			next(r for r in template.rows if r.reference_code == "GTL").calculation_formula = "L+E+NP+NP+UP"
			template.save()
			duplicate = run(["_Test Fiscal Year 2027"])[0]
			self.assertEqual(duplicate["overall_readiness"], "NOT VERIFIED")
			self.assertEqual(
				duplicate["native_profit_semantics"]["paths"]["current_profit"]["status"], "duplicated"
			)
			self.assertEqual(
				(duplicate["prototype"]["credit_total"], duplicate["prototype"]["reconciliation_difference"]),
				(50862, 210),
			)
			template.reload()
			next(r for r in template.rows if r.reference_code == "GTL").calculation_formula = "L+E+abs(NP)+UP"
			template.save()
			unsupported = run(["_Test Fiscal Year 2027"])[0]
			self.assertEqual(unsupported["overall_readiness"], "NOT VERIFIED")
			self.assertIsNone(unsupported["presentation"])
			with self.assertRaises(frappe.ValidationError):
				s09(["_Test Fiscal Year 2027"])
			template.reload()
			next(r for r in template.rows if r.reference_code == "GTL").calculation_formula = "L+E+NP+UP"
			template.save()
			for book in ("S06 Test Book A", "S06 Test Book B"):
				frappe.get_doc({"doctype": "Finance Book", "finance_book_name": book}).insert()
			journal("Administrative Expenses - S00", "Cash - S00", 5, finance_book="S06 Test Book A")
			book_a = run(
				["_Test Fiscal Year 2027"],
				{"finance_book": "S06 Test Book A", "include_default_book_entries": 1},
			)[0]
			book_b = run(
				["_Test Fiscal Year 2027"],
				{"finance_book": "S06 Test Book B", "include_default_book_entries": 1},
			)[0]
			expected(book_a, (51067, 25000, 26207, -215, 75, 51067))
			expected(book_b, (51072, 25000, 26207, -210, 75, 51072))
			for book, native in (("S06 Test Book A", book_a), ("S06 Test Book B", book_b)):
				_, integrated_book, _, *_ = s09(["_Test Fiscal Year 2027"], {"finance_book": book})
				self.assertEqual(integrated_book[-1]["asset_0"], native["native"]["asset"])
				self.assertEqual(integrated_book[-1]["credit_0"], native["native"]["total"])
			book_only = {"finance_book": "S06 Test Book A", "include_default_book_entries": 0}
			book_only_native = run(["_Test Fiscal Year 2027"], book_only)[0]
			_, integrated_only, _, *_ = s09(["_Test Fiscal Year 2027"], book_only)
			self.assertEqual(integrated_only[-1]["asset_0"], book_only_native["native"]["asset"])
			self.assertEqual(integrated_only[-1]["credit_0"], book_only_native["native"]["total"])
			with patch(
				"hamers_item_coding.eiva_cfo_reporting.s06_two_sided.compare_fiscal_years",
				side_effect=RuntimeError("native failed"),
			):
				with self.assertRaisesRegex(RuntimeError, "native failed"):
					run(["_Test Fiscal Year 2027"])
			with patch(
				"hamers_item_coding.eiva_cfo_reporting.s06_two_sided.frappe.safe_eval",
				side_effect=ValueError("native formula failed"),
			):
				with self.assertRaises(UnsupportedNativeResult):
					run(["_Test Fiscal Year 2027"])
			with patch(
				"hamers_item_coding.eiva_cfo_reporting.s06_two_sided.rounded",
				side_effect=ValueError("rounding failed"),
			):
				with self.assertRaisesRegex(UnsupportedNativeResult, "rounding failed"):
					run(["_Test Fiscal Year 2027"])
			with self.assertRaises(UnsupportedNativeResult):
				execute_prototype(company, name, ["2026"], refs, {"cost_center": "unsupported"})
			with patch.dict(frappe.conf, {"db_port": 13318}):
				with self.assertRaisesRegex(UnsupportedNativeResult, "confirmed isolated worker"):
					execute_prototype(company, name, ["2026"], refs)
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
						execute_prototype(company, name, ["2026"], refs)
					self.assertNotIn("Cash - S00", str(denied.exception))
				finally:
					frappe.set_user("Administrator")
			try:
				frappe.set_user("Guest")
				with self.assertRaises(frappe.PermissionError):
					execute_prototype(company, name, ["2026"], refs)
			finally:
				frappe.set_user("Administrator")
		finally:
			frappe.db.rollback(save_point="s06_two_sided")
			frappe.local.lang = original_language
		self.assertEqual(before, {d: frappe.db.count(d) for d in before})
		self.assertEqual(frappe.db.get_value("Period Closing Voucher", "ACC-PCV-2026-00002", "docstatus"), 1)
