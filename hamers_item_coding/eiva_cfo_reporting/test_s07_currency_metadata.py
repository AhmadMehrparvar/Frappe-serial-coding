import unittest

from hamers_item_coding.eiva_cfo_reporting.s02_native_profit import UnsupportedNativeResult
from hamers_item_coding.eiva_cfo_reporting.s07_currency_metadata import fix_segment_currency_columns


class SegmentCurrencyTests(unittest.TestCase):
	def test_segments_are_independent_and_input_is_unchanged(self):
		columns = [
			{"fieldname": "seg_0_currency", "fieldtype": "Link"},
			{"fieldname": "seg_0_dec_2025", "fieldtype": "Currency", "options": "currency"},
			{"fieldname": "seg_1_currency", "fieldtype": "Link"},
			{"fieldname": "seg_1_dec_2025", "fieldtype": "Currency", "options": "currency"},
		]
		out = fix_segment_currency_columns(columns)
		self.assertEqual(out[1]["options"], "seg_0_currency")
		self.assertEqual(out[3]["options"], "seg_1_currency")
		self.assertEqual(columns[1]["options"], "currency")

	def test_missing_currency_field_fails(self):
		with self.assertRaises(UnsupportedNativeResult):
			fix_segment_currency_columns([{"fieldname": "seg_0_x", "fieldtype": "Currency"}])

	def test_multiple_years_keep_one_currency_field_per_segment(self):
		columns = []
		for segment in (0, 1):
			columns.append({"fieldname": f"seg_{segment}_currency", "fieldtype": "Link"})
			for year in (2025, 2026, 2027):
				columns.append(
					{"fieldname": f"seg_{segment}_dec_{year}", "fieldtype": "Currency", "options": "currency"}
				)
		out = fix_segment_currency_columns(columns)
		for column in out:
			if column["fieldtype"] == "Currency":
				self.assertEqual(column["options"], column["fieldname"].split("_dec_")[0] + "_currency")
