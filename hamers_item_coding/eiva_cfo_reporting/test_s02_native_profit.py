import copy
import unittest
from unittest.mock import patch

from hamers_item_coding.eiva_cfo_reporting.s02_native_profit import (
	UnsupportedNativeResult,
	parse_native_result,
)


def fixture():
	columns = [{"fieldname": "dec_2027", "fieldtype": "Currency"}]

	def row(label, value, opening=None):
		data = {"account": "'" + label + "'", "dec_2027": value}
		if opening is not None:
			data["opening_balance"] = opening
		return data

	return columns, [
		row("Total Asset (Debit)", 51275, 51075),
		{},
		row("Total Liability (Credit)", 25000, 25000),
		{},
		row("Total Equity (Credit)", 26275, 26075),
		{},
		{"dec_2027": 0, "total": 0},
		row("Total (Credit)", 51275),
	]


class NativeProfitParserTests(unittest.TestCase):
	def setUp(self):
		translation = patch(
			"hamers_item_coding.eiva_cfo_reporting.s02_native_profit._", side_effect=lambda s: s
		)
		translation.start()
		self.addCleanup(translation.stop)

	def test_valid_unnamed_zero(self):
		result = parse_native_result(fixture())
		self.assertEqual(result["current_profit"]["dec_2027"], 0)
		self.assertEqual(
			result["profit_row_status"],
			{"current": "validated_unnamed_zero", "unclosed": "validated_absent_zero"},
		)
		self.assertEqual(result["equity"]["dec_2027"], 26275)

	def test_named_loss_and_prior_profit(self):
		columns, rows = fixture()
		rows[4]["opening_balance"] = 26000
		rows[4]["dec_2027"] = 26200
		rows[0]["dec_2027"] = rows[-1]["dec_2027"] = 51075
		rows[-2] = {"account": "'Provisional Profit / Loss (Credit)'", "dec_2027": -200}
		rows.insert(-2, {"account": "'Unclosed Fiscal Years Profit / Loss (Credit)'", "dec_2027": 75})
		result = parse_native_result((columns, rows))
		self.assertEqual(result["current_profit"]["dec_2027"], -200)
		self.assertEqual(result["unclosed_profit"]["dec_2027"], 75)
		self.assertEqual(result["profit_row_status"], {"current": "named", "unclosed": "named"})

	def test_duplicate_missing_and_wrong_order_fail_closed(self):
		columns, rows = fixture()
		for changed in (
			rows[:-2] + [rows[-1]],
			rows + [copy.deepcopy(rows[-1])],
			rows[:-2] + [rows[-1], rows[-2]],
		):
			with self.assertRaises(UnsupportedNativeResult):
				parse_native_result((columns, changed))
		rows[-2].pop("dec_2027")
		with self.assertRaises(UnsupportedNativeResult):
			parse_native_result((columns, rows))

	def test_unknown_version_fails(self):
		with self.assertRaises(UnsupportedNativeResult):
			parse_native_result(fixture(), version="99.0.0")

	def test_partial_nonzero_multiple_periods(self):
		columns, rows = fixture()
		columns.append({"fieldname": "dec_2026", "fieldtype": "Currency"})
		for row in rows:
			if row:
				row["dec_2026"] = row["dec_2027"]
		rows[-2] = {"account": "'Provisional Profit / Loss (Credit)'", "dec_2027": 0, "dec_2026": 75}
		rows[0]["dec_2026"] += 75
		rows[-1]["dec_2026"] += 75
		result = parse_native_result((columns, rows))
		self.assertEqual(result["current_profit"]["dec_2026"], 75)
		self.assertEqual(result["current_profit"]["dec_2027"], 0)

	def test_unexpected_anonymous_and_unclosed_missing_fail(self):
		columns, rows = fixture()
		changed = copy.deepcopy(rows)
		changed.insert(1, {"dec_2027": 0, "total": 0})
		with self.assertRaises(UnsupportedNativeResult):
			parse_native_result((columns, changed))
		rows[4]["opening_balance"] = 26000
		with self.assertRaises(UnsupportedNativeResult):
			parse_native_result((columns, rows))

	def test_unnamed_total_and_equity_separator_are_validated(self):
		columns, rows = fixture()
		rows[-2]["total"] = 1
		with self.assertRaises(UnsupportedNativeResult):
			parse_native_result((columns, rows))
		columns, rows = fixture()
		rows.insert(-2, {"account": "unexpected", "dec_2027": 0})
		with self.assertRaises(UnsupportedNativeResult):
			parse_native_result((columns, rows))
