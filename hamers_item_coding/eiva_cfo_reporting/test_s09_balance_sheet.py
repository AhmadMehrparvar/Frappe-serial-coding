"""Boundary tests for the disposable two-sided report mode."""

import unittest
from decimal import Decimal
from unittest.mock import patch

import frappe

from hamers_item_coding.eiva_cfo_reporting.s09_balance_sheet import _report_number, execute_two_sided


class TwoSidedReportBoundaries(unittest.TestCase):
	def setUp(self):
		self.filters = {
			"balance_sheet_view": "two_sided",
			"company": "S00 Synthetic IRR",
			"comparison_year_1": "2026",
		}
		self.guard = patch("hamers_item_coding.eiva_cfo_reporting.s09_balance_sheet.require_preview_access")
		self.guard.start()
		self.addCleanup(self.guard.stop)

	def test_existing_analytical_filters_are_rejected(self):
		for name in (
			"fiscal_year",
			"from_date",
			"to_date",
			"account_level",
			"account_scope",
			"voucher_type",
			"voucher_subtype",
			"voucher_category",
			"voucher_from",
			"voucher_to",
			"ledger_from",
			"ledger_to",
			"cost_center",
			"project",
			"dimension_field",
			"dimension_value",
			"presentation_currency",
		):
			with self.subTest(filter=name), self.assertRaises(frappe.ValidationError):
				execute_two_sided({**self.filters, name: "value"})

	def test_other_company_and_gapped_years_are_rejected(self):
		for filters in (
			{**self.filters, "company": "Other"},
			{**self.filters, "comparison_year_3": "2028"},
			{**self.filters, "comparison_year_1": ""},
		):
			with self.subTest(filters=filters), self.assertRaises(frappe.ValidationError):
				execute_two_sided(filters)

	def test_invalid_book_checkbox_is_rejected(self):
		with self.assertRaises(frappe.ValidationError):
			execute_two_sided({**self.filters, "include_default_book_entries": "invalid"})


class NumericOutputTests(unittest.TestCase):
	def test_safe_decimal_becomes_numeric_and_unsafe_value_fails(self):
		self.assertIsInstance(_report_number(Decimal("51075.00")), float)
		self.assertEqual(_report_number(Decimal("-200")), -200)
		self.assertIsNone(_report_number(None))
		for unsafe in ("9007199254740993", "1234567890123456"):
			with self.subTest(value=unsafe), self.assertRaises(frappe.ValidationError):
				_report_number(Decimal(unsafe))


class LegacyReportBoundaryTests(unittest.TestCase):
	def test_empty_view_option_does_not_change_legacy_filters(self):
		from hamers_item_coding.eiva_cfo_reporting.balance_sheet import execute

		with patch(
			"hamers_item_coding.eiva_cfo_reporting.balance_sheet.require_reporting",
			side_effect=RuntimeError("stop"),
		) as guard:
			with self.assertRaisesRegex(RuntimeError, "stop"):
				execute({"company": "Example", "balance_sheet_view": ""})
		guard.assert_called_once_with("Eiva Semantic Balance Sheet", {"company": "Example"})
