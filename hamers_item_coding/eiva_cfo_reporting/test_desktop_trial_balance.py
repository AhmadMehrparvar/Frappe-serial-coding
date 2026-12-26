import unittest
from unittest.mock import Mock, patch

import frappe

from hamers_item_coding.eiva_cfo_reporting import desktop_trial_balance as report


class TrialBalanceAccessTests(unittest.TestCase):
    def setUp(self):
        translate = patch.object(report, "_", side_effect=lambda message: message)
        translate.start()
        self.addCleanup(translate.stop)

    def test_disabled_report_does_not_read_the_ledger(self):
        with (
            patch.object(report, "get_report_doc"),
            patch.object(report.frappe, "db", Mock()) as database,
            patch.object(report.frappe, "throw", side_effect=frappe.PermissionError),
            patch.object(report.trial_balance, "execute") as native,
        ):
            database.get_single_value.return_value = "0"
            with self.assertRaises(frappe.PermissionError):
                report.execute({"company": "Example"})
            native.assert_not_called()

    def test_report_permission_is_checked_before_site_configuration(self):
        with (
            patch.object(report, "get_report_doc", side_effect=frappe.PermissionError),
            patch.object(report.frappe, "db", Mock()) as database,
        ):
            with self.assertRaises(frappe.PermissionError):
                report.execute({"company": "Example"})
            database.get_single_value.assert_not_called()

    def test_row_restriction_stops_native_report_before_any_aggregation(self):
        with (
            patch.object(report, "get_report_doc"),
            patch.object(report.frappe, "db", Mock()) as database,
            patch.object(report.frappe, "session", Mock()) as session,
            patch.object(report.frappe, "has_permission", return_value=True),
            patch.object(report.frappe, "throw", side_effect=frappe.PermissionError),
            patch.object(report.trial_balance, "validate_company_permission"),
            patch.object(report, "get_user_permissions", return_value={}),
            patch.object(report, "build_match_conditions", return_value="ledger restriction"),
            patch.object(report.trial_balance, "execute") as native,
        ):
            database.get_single_value.return_value = "1"
            session.user = "Restricted User"
            with self.assertRaises(frappe.PermissionError):
                report.execute({"company": "Example"})
            native.assert_not_called()
