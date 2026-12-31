"""Output boundaries and numeric spreadsheet cells for the S07 preview."""

import io
import unittest
from decimal import Decimal

import frappe
import openpyxl
from frappe.utils.xlsxutils import make_xlsx

from hamers_item_coding.eiva_cfo_reporting.s07_output import output_data, spreadsheet_data


def year():
	return {
		"fiscal_year": "2026",
		"start_date": "2026-01-01",
		"as_of_date": "2026-12-31",
		"native": {"currency": "IRR"},
		"presentation": {"columns": []},
		"prototype": {
			"asset": Decimal("51075"),
			"liability": Decimal("25000"),
			"equity": Decimal("26075"),
			"current_profit": Decimal("0"),
			"unclosed_profit": Decimal("0"),
			"asset_total": Decimal("51075"),
			"credit_total": Decimal("51075"),
			"reconciliation_difference": Decimal("0"),
		},
		"selection_coverage": {"status": "NOT VERIFIED"},
		"formula_inclusion": {"status": "PASS", "integrated_status": "NOT VERIFIED"},
		"native_profit_semantics": {"status": "PASS"},
		"overall_readiness": "NOT VERIFIED",
	}


class PreviewOutputTests(unittest.TestCase):
	def test_numeric_cells_and_unverified_status(self):
		data = output_data({"company": "S00 Synthetic IRR", "finance_book": "", "years": [year()]})
		workbook = make_xlsx(spreadsheet_data(data), "Preview").getvalue()
		sheet = openpyxl.load_workbook(io.BytesIO(workbook), data_only=False).active
		cells = [cell for row in sheet for cell in row]
		self.assertTrue(any(c.value == 51075 and c.data_type == "n" for c in cells))
		self.assertTrue(any(c.value == "NOT VERIFIED" for c in cells))
		self.assertTrue(any("IRR" in str(c.value) for c in cells))

	def test_excel_text_is_not_a_formula(self):
		data = output_data({"company": "=BAD()", "finance_book": "+BAD", "years": [year()]})
		workbook = make_xlsx(spreadsheet_data(data), "Preview").getvalue()
		sheet = openpyxl.load_workbook(io.BytesIO(workbook), data_only=False).active
		self.assertFalse(any(c.data_type == "f" for row in sheet for c in row))

	def test_missing_presentation_is_rejected(self):
		y = year()
		y["presentation"] = None
		with self.assertRaises(frappe.ValidationError):
			output_data({"company": "x", "finance_book": "", "years": [y]})
