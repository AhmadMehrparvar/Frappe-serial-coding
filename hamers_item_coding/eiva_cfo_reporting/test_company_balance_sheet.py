"""Configured company Balance Sheet regression tests on the disposable worker."""

import json
import os
import unittest

import frappe

from hamers_item_coding.eiva_cfo_reporting.balance_sheet import execute
from hamers_item_coding.eiva_cfo_reporting.s02_native_profit import require_disposable_site
from hamers_item_coding.eiva_cfo_reporting.s09_balance_sheet import PROFILE

COMPANY = "S00 Synthetic IRR"
TEMPLATE = "Eiva Configured Company Test"
REFS = {
	"noncurrent_asset": "NCA",
	"current_asset": "CA",
	"asset": "A",
	"asset_total": "GTA",
	"noncurrent_liability": "NCL",
	"current_liability": "CL",
	"liability": "L",
	"equity": "E",
	"current_profit": "NP",
	"unclosed_profit": "UP",
	"credit_total": "GTL",
}
FILTERS = {
	"balance_sheet_view": "company_two_sided",
	"company": COMPANY,
	"comparison_year_1": "_Test Fiscal Year 2025",
	"comparison_year_2": "2026",
	"comparison_year_3": "_Test Fiscal Year 2027",
	"include_default_book_entries": 1,
}


def make_profile():
	"""Create a synthetic fixture; never call this on an operational site."""
	require_disposable_site()
	assert frappe.local.site == "hamers.localhost" and str(frappe.conf.db_port) == "13317"
	assert not frappe.db.exists(PROFILE, COMPANY)
	assert not frappe.db.exists("Financial Report Template", TEMPLATE)

	def account(ref, root, names=(), listed=True):
		expression = ["root_type", "=", root]
		if names:
			expression = {"and": [expression, ["name", "in" if listed else "not in", list(names)]]}
		return {
			"reference_code": ref,
			"display_name": ref,
			"data_source": "Account Data",
			"calculation_formula": json.dumps(expression),
			"balance_type": "Closing Balance",
			"reverse_sign": int(root != "Asset"),
		}

	def calc(ref, expression):
		return {
			"reference_code": ref,
			"display_name": ref,
			"data_source": "Calculated Amount",
			"calculation_formula": expression,
		}

	fixed = ("Capital Equipment - S00", "Accumulated Depreciation - S00")
	long_term = ("Secured Loans - S00",)
	template = frappe.get_doc(
		{
			"doctype": "Financial Report Template",
			"template_name": TEMPLATE,
			"report_type": "Balance Sheet",
			"rows": [
				account("NCA", "Asset", fixed),
				account("CA", "Asset", fixed, False),
				calc("A", "NCA+CA"),
				{"data_source": "Column Break"},
				account("E", "Equity"),
				account("NCL", "Liability", long_term),
				account("CL", "Liability", long_term, False),
				calc("L", "NCL+CL"),
				calc("NP", "0"),
				calc("UP", "0"),
				{"data_source": "Section Break"},
				calc("GTA", "A"),
				{"data_source": "Column Break"},
				calc("GTL", "E+L+NP+UP"),
			],
		}
	).insert()
	profile = frappe.get_doc(
		{
			"doctype": PROFILE,
			"company": COMPANY,
			"enabled": 1,
			"report_template": template.name,
			**REFS,
		}
	).insert()
	return template, profile


@unittest.skipUnless(os.environ.get("EIVA_COMPANY_TEST") == "1", "requires disposable worker opt-in")
class CompanyBalanceSheetTests(unittest.TestCase):
	def test_configured_balance_and_fail_closed_paths(self):
		require_disposable_site()
		user = frappe.session.user
		frappe.set_user("Administrator")
		frappe.db.savepoint("eiva_company_profile")
		try:
			with self.assertRaisesRegex(frappe.ValidationError, "profile"):
				execute(FILTERS)
			template, profile = make_profile()
			_, rows, *_ = execute(FILTERS)
			for side in ("asset", "credit"):
				self.assertEqual([rows[-1][f"{side}_{i}"] for i in range(3)], [1000, 51075, 51275])
			self.assertEqual(rows[-2]["asset_1"], 0)
			self.assertEqual([rows[-8]["asset_1"], rows[-7]["asset_1"]], [25000, 26075])
			self.assertEqual([rows[-7]["credit_1"], rows[-6]["credit_1"]], [10000, 15000])
			with self.assertRaises(frappe.ValidationError):
				execute({**FILTERS, "cost_center": "unsupported"})
			template.rows[0].display_name = "Changed after review"
			template.save()
			with self.assertRaisesRegex(frappe.ValidationError, "template changed"):
				execute(FILTERS)
			template.rows[1].calculation_formula = json.dumps(["root_type", "=", "Asset"])
			template.save()
			profile.save()
			with self.assertRaisesRegex(frappe.ValidationError, "coverage"):
				execute(FILTERS)
		finally:
			frappe.db.rollback(save_point="eiva_company_profile")
			frappe.set_user(user)
