import unittest
from unittest.mock import patch

import frappe

from hamers_item_coding.eiva_cfo_reporting.account_level_suggestions import (
    COMPANY,
    classify_accounts,
    suggest_account_levels,
)


class AccountLevelSuggestionTests(unittest.TestCase):
    def test_only_confirmed_titles_and_parents_are_suggested(self):
        rows = [
            frappe._dict(name="11", account_number="11", account_name="parent", parent_account=None),
            frappe._dict(name="111", account_number="111", account_name="دارایی‌های ثابت مشهود", parent_account="11"),
            frappe._dict(name="1111", account_number="1111", account_name="زمین و ساختمان", parent_account="111"),
            frappe._dict(name="111101", account_number="111101", account_name="زمین", parent_account="1111"),
            frappe._dict(name="111102", account_number="111102", account_name="ساختمان و تأسیسات", parent_account="1111"),
            frappe._dict(name="other", account_number="121", account_name="other", parent_account="11"),
        ]
        result = classify_accounts(COMPANY, rows)
        self.assertEqual([x["account_level"] for x in result], ["", "general", "subsidiary", "fixed_detail_1", "fixed_detail_1", ""])
        rows[3].parent_account = "11"
        self.assertEqual(classify_accounts(COMPANY, rows)[3]["account_level"], "")
        self.assertTrue(all(not x["account_level"] for x in classify_accounts("Other", rows)))

    def test_access_denied_before_account_query(self):
        with patch("frappe.has_permission", side_effect=frappe.PermissionError), patch("frappe.get_list") as get_list:
            with self.assertRaises(frappe.PermissionError):
                suggest_account_levels(COMPANY)
            get_list.assert_not_called()
