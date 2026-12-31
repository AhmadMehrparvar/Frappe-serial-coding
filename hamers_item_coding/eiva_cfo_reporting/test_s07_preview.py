"""Security and request boundary checks for the disposable preview."""

import unittest
from unittest.mock import patch

import frappe

from hamers_item_coding.eiva_cfo_reporting import s07_preview
from hamers_item_coding.eiva_cfo_reporting.s02_native_profit import UnsupportedNativeResult


class PreviewBoundaryTests(unittest.TestCase):
	def setUp(self):
		frappe.local.form_dict = frappe._dict()

	def test_worker_site_and_port_are_required(self):
		with (
			patch.object(s07_preview, "require_disposable_site"),
			patch.object(frappe.local, "site", "wrong"),
		):
			with self.assertRaises(UnsupportedNativeResult):
				s07_preview.require_preview_access()

	def test_unsupported_filter_is_rejected(self):
		frappe.local.form_dict = frappe._dict(cost_center="X")
		with patch.object(s07_preview, "require_preview_access"), self.assertRaises(frappe.ValidationError):
			s07_preview.preview('["2026"]')

	def test_invalid_fiscal_selection_is_rejected(self):
		with patch.object(s07_preview, "require_preview_access"), self.assertRaises(frappe.ValidationError):
			s07_preview.preview("[]")

	def test_result_preserves_separate_statuses_but_not_account_details(self):
		year = {
			"accounts": [{"account": "private"}],
			"selection_coverage": {"status": "NOT VERIFIED"},
			"formula_inclusion": {"status": "PASS"},
			"native_profit_semantics": {"status": "PASS"},
			"overall_readiness": "NOT VERIFIED",
		}
		with (
			patch.object(s07_preview, "require_preview_access"),
			patch.object(s07_preview, "execute_prototype", return_value={"years": [year]}),
		):
			result = s07_preview.preview('["2026"]')
		self.assertNotIn("accounts", result["years"][0])
		self.assertEqual(result["years"][0]["overall_readiness"], "NOT VERIFIED")
		self.assertEqual(result["years"][0]["selection_coverage"]["status"], "NOT VERIFIED")
