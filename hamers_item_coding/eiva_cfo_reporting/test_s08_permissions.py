"""Opt-in role and company boundary tests on the disposable worker."""

import json
import os
import unittest
from unittest.mock import patch

import frappe

from hamers_item_coding.eiva_cfo_reporting.s02_native_profit import require_disposable_site
from hamers_item_coding.eiva_cfo_reporting.s04_account_coverage import inspect_coverage
from hamers_item_coding.eiva_cfo_reporting.s07_output import download
from hamers_item_coding.eiva_cfo_reporting.s07_preview import preview


@unittest.skipUnless(os.environ.get("S08_DISPOSABLE_TEST") == "1", "requires disposable worker")
class FinancePreviewPermissions(unittest.TestCase):
	def test_finance_and_restriction_boundaries(self):
		require_disposable_site()
		self.assertEqual((frappe.local.site, frappe.conf.db_port), ("hamers.localhost", 13317))
		frappe.set_user("Administrator")
		users = {
			role: f"s08.unittest.{role}@example.com"
			for role in ("finance", "restricted", "other", "unauthorized")
		}
		self.assertTrue(all(not frappe.db.exists("User", user) for user in users.values()))
		before = frappe.db.count("User")
		frappe.db.savepoint("s08_roles")
		try:
			for role, user in users.items():
				roles = [] if role == "unauthorized" else [{"role": "Accounts Manager"}]
				frappe.get_doc(
					{
						"doctype": "User",
						"email": user,
						"first_name": "S08 test",
						"user_type": "System User",
						"send_welcome_email": 0,
						"roles": roles,
					}
				).insert()
			account = frappe.get_all(
				"Account", filters={"company": "S00 Synthetic IRR", "is_group": 0}, pluck="name", limit=1
			)[0]
			frappe.get_doc(
				{
					"doctype": "User Permission",
					"user": users["restricted"],
					"allow": "Account",
					"for_value": account,
					"apply_to_all_doctypes": 0,
					"applicable_for": "GL Entry",
				}
			).insert()
			frappe.get_doc(
				{
					"doctype": "User Permission",
					"user": users["other"],
					"allow": "Company",
					"for_value": "_Test Company",
				}
			).insert()
			for user in users.values():
				frappe.clear_cache(user=user)
			frappe.set_user(users["finance"])
			self.assertNotIn("System Manager", frappe.get_roles())
			self.assertFalse(frappe.has_permission("Eiva CFO Reporting Settings", "read"))
			self.assertFalse(frappe.has_permission("Eiva CFO Reporting Settings", "write"))
			with self.assertRaises(frappe.PermissionError):
				inspect_coverage("S00 Synthetic IRR", "S07 UNAPPROVED Preview", "2026")
			frappe.local.form_dict = frappe._dict()
			get_single = frappe.get_single

			def no_settings_document(doctype, *args, **kwargs):
				if doctype == "Eiva CFO Reporting Settings":
					raise AssertionError("Preview must not read the settings document")
				return get_single(doctype, *args, **kwargs)

			with patch.object(frappe, "get_single", side_effect=no_settings_document):
				result = preview(json.dumps(["2026"]))
			self.assertEqual(result["years"][0]["prototype"]["asset"], 51075)
			self.assertEqual(result["years"][0]["semantic_mapping_review"], "NOT EVALUATED")
			self.assertNotIn("accounts", result["years"][0])
			for role in ("restricted", "other", "unauthorized"):
				frappe.set_user(users[role])
				frappe.local.form_dict = frappe._dict()
				with self.assertRaises(frappe.PermissionError, msg=role):
					preview(json.dumps(["2026"]))
				with self.assertRaises(frappe.PermissionError, msg=role):
					download(json.dumps(["2026"]), "xlsx")
		finally:
			frappe.set_user("Administrator")
			frappe.db.rollback(save_point="s08_roles")
			for user in users.values():
				frappe.clear_cache(user=user)
			self.assertEqual(before, frappe.db.count("User"))
			self.assertTrue(all(not frappe.db.exists("User", user) for user in users.values()))
