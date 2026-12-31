import unittest
from unittest.mock import Mock, patch

import frappe

from hamers_item_coding.eiva_cfo_reporting.s05_formula_coverage import (
	UnsupportedFormula,
	_classify,
	_trace_target,
	_verify_inclusion,
)


def row(ref, source, formula=None, reverse=0):
	return frappe._dict(
		reference_code=ref, data_source=source, calculation_formula=formula, reverse_sign=reverse
	)


class FormulaPathTests(unittest.TestCase):
	def setUp(self):
		self.rows = {"A": row("A", "Account Data"), "S": row("S", "Calculated Amount", "A")}
		self.account = {"status": "covered_once"}

	def result(self, formula):
		self.rows["T"] = row("T", "Calculated Amount", formula)
		paths = _trace_target("T", self.rows)
		return paths, _classify(self.account, paths, sum(p["coefficient"] for p in paths), 1)

	def test_once_subtotal_repeated_cancelled_and_net_once(self):
		for formula, expected, coefficient in (
			("A", "included_once", 1),
			("S", "included_once", 1),
			("A+A", "repeated", 2),
			("A-A", "cancelled", 0),
			("A+A-A", "included_once", 1),
			("-A", "unexpected_sign", -1),
		):
			with self.subTest(formula=formula):
				paths, status = self.result(formula)
				self.assertEqual(status, expected)
				self.assertEqual(sum(p["coefficient"] for p in paths), coefficient)

	def test_hidden_signs_and_overlap(self):
		self.rows["A"].reverse_sign = 1
		self.rows["S"].reverse_sign = 1
		paths, status = self.result("S")
		self.assertEqual(status, "included_once")
		self.assertEqual(paths[0]["path"], ["T", "S", "A"])
		self.assertEqual(_classify({"status": "overlap"}, paths, 1, 1), "overlapping_sources")

	def test_unsupported_missing_and_cycles(self):
		for formula in ("abs(A)", "A * 2", "A + MISSING", "A / 0", "A +"):
			with self.subTest(formula=formula), self.assertRaises(UnsupportedFormula):
				self.result(formula)
		self.rows["S"].calculation_formula = "T"
		with self.assertRaisesRegex(UnsupportedFormula, "cyclic"):
			self.result("S")
		with self.assertRaisesRegex(UnsupportedFormula, "depth_limit"):
			self.result("+".join(["A"] * 40))
		self.rows["T"] = row("T", "Calculated Amount", ["A"])
		with self.assertRaisesRegex(UnsupportedFormula, "invalid_formula_syntax"):
			_trace_target("T", self.rows)

	def test_native_formula_failure_is_not_converted_to_zero(self):
		self.rows["T"] = row("T", "Calculated Amount", "A")
		paths = _trace_target("T", self.rows)
		entry = {
			"account": "x",
			"rows": [{"reference": "A", "reverse_sign": 0}],
			"closing_debit_minus_credit": 0,
		}
		detail = Mock()
		detail.get_period.return_value = frappe._dict(closing=0)
		calculator = Mock()
		calculator.precision = 2
		calculator.validator.validate.return_value.issues = []
		calculator._build_context.return_value = {"A": 0}
		with (
			patch(
				"hamers_item_coding.eiva_cfo_reporting.s05_formula_coverage.frappe.db.get_value",
				return_value="Asset",
			),
			patch(
				"hamers_item_coding.eiva_cfo_reporting.s05_formula_coverage.frappe.safe_eval",
				side_effect=ValueError("native failure"),
			),
		):
			with self.assertRaisesRegex(UnsupportedFormula, "native_formula_execution_failed"):
				_verify_inclusion(
					entry,
					{"reference": "T", "native_total": "asset"},
					paths,
					self.rows,
					{"A": {"x": detail}},
					{"A": [0]},
					[frappe._dict(key="2027")],
					lambda *_: calculator,
					{"asset": 0},
					{"A"},
					{"A": 0, "T": 1},
					None,
				)
		with (
			patch(
				"hamers_item_coding.eiva_cfo_reporting.s05_formula_coverage.frappe.db.get_value",
				return_value="Asset",
			),
			patch(
				"hamers_item_coding.eiva_cfo_reporting.s05_formula_coverage.frappe.safe_eval", return_value=0
			),
			patch(
				"hamers_item_coding.eiva_cfo_reporting.s05_formula_coverage.rounded",
				side_effect=ValueError("rounding failed"),
			),
		):
			with self.assertRaisesRegex(UnsupportedFormula, "native_rounding_failed"):
				_verify_inclusion(
					entry,
					{"reference": "T", "native_total": "asset"},
					paths,
					self.rows,
					{"A": {"x": detail}},
					{"A": [0]},
					[frappe._dict(key="2027")],
					lambda *_: calculator,
					{"asset": 0},
					{"A"},
					{"A": 0, "T": 1},
					None,
				)
