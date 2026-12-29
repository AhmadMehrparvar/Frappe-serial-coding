import datetime
import unittest
from unittest.mock import patch

from hamers_item_coding.eiva_cfo_reporting import s03_fiscal_comparison as comparison
from hamers_item_coding.eiva_cfo_reporting.s02_native_profit import UnsupportedNativeResult


class Year:
	def __init__(self, name, start, end, disabled=0, companies=()):
		self.name, self.year_start_date, self.year_end_date = name, start, end
		self.disabled = disabled
		self.companies = [type("Company", (), {"company": company})() for company in companies]


def parsed(value):
	return {
		"periods": ["period"],
		"profit_row_status": {"current": "named", "unclosed": "named"},
		**{
			key: {"period": value}
			for key in ("current_profit", "unclosed_profit", "asset", "liability", "equity", "total")
		},
	}


class ComparisonTests(unittest.TestCase):
	def setUp(self):
		self.years = {
			"2026": Year("2026", datetime.date(2026, 1, 1), datetime.date(2026, 12, 31)),
			"2027": Year("2027", datetime.date(2027, 1, 1), datetime.date(2027, 12, 31)),
		}
		for name, kwargs in (
			("require_disposable_site", {}),
			("require_reporting", {}),
			("frappe.has_permission", {}),
			("frappe.db.exists", {"return_value": True}),
			("frappe.get_doc", {"side_effect": lambda doctype, name: self.years[name]}),
			("frappe.get_all", {"return_value": []}),
			("frappe.get_cached_value", {"return_value": "IRR"}),
		):
			m = (
				patch.object(comparison, name, **kwargs)
				if "." not in name
				else patch.object(
					comparison.frappe.db if name == "frappe.db.exists" else comparison.frappe,
					name.split(".")[-1],
					**kwargs,
				)
			)
			m.start()
			self.addCleanup(m.stop)

	def compare(self, years=("2026", "2027"), options=None):
		return comparison.compare_fiscal_years("S00 Synthetic IRR", years, options)

	def test_independent_execution_and_filter_forwarding(self):
		with patch.object(comparison, "execute_isolated", side_effect=[parsed(75), parsed(-200)]) as run:
			result = self.compare(options={"finance_book": "Book", "include_default_book_entries": 0})
		self.assertEqual([r["current_profit"] for r in result], [75, -200])
		self.assertEqual([c.args[0]["from_fiscal_year"] for c in run.call_args_list], ["2026", "2027"])
		self.assertTrue(
			all(
				c.args[0]["finance_book"] == "Book" and c.args[0]["include_default_book_entries"] == 0
				for c in run.call_args_list
			)
		)
		self.assertEqual(result[0]["retained_earnings"]["status"], "not_separately_identified")

	def test_invalid_years_and_filters_fail(self):
		for years, options in (
			(("2026", "2026"), None),
			(("2026",), {"cost_center": "x"}),
			(("2026", "missing"), None),
		):
			if "missing" in years:
				with patch.object(comparison.frappe.db, "exists", side_effect=lambda dt, n: n != "missing"):
					with self.assertRaises(UnsupportedNativeResult):
						self.compare(years, options)
			else:
				with self.assertRaises(UnsupportedNativeResult):
					self.compare(years, options)
		self.years["2027"].disabled = 1
		with self.assertRaises(UnsupportedNativeResult):
			self.compare()
		self.years["2027"].disabled = 0
		self.years["2027"].companies = [type("Company", (), {"company": "Other"})()]
		with self.assertRaises(UnsupportedNativeResult):
			self.compare()
		self.years["2027"].companies = []
		self.years["2027"].year_start_date = datetime.date(2026, 12, 31)
		with self.assertRaises(UnsupportedNativeResult):
			self.compare()

	def test_other_overlapping_year_and_native_errors_fail(self):
		with patch.object(comparison.frappe, "get_all", side_effect=[["other"], []]):
			with self.assertRaises(UnsupportedNativeResult):
				self.compare()
		with patch.object(comparison, "execute_isolated", side_effect=RuntimeError("native failed")):
			with self.assertRaisesRegex(RuntimeError, "native failed"):
				self.compare()
		with self.assertRaises(UnsupportedNativeResult):
			comparison.compare_fiscal_years("Other", ["2026"])
