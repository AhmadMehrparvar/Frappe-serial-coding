import unittest
from decimal import Decimal
from unittest.mock import Mock, patch

import frappe

from hamers_item_coding.eiva_cfo_reporting import desktop_trial_balance as report
from hamers_item_coding.eiva_cfo_reporting.semantic_levels import AccountLevel, AccountNode, Balance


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


class TrialBalanceFormatTests(TrialBalanceAccessTests):
    def test_analytical_report_warns_about_partial_population(self):
        account = {"a": AccountNode(None, False, AccountLevel.GENERAL)}
        with patch.object(report, "_", side_effect=lambda text: text), patch.object(
            report.trial_balance, "get_columns", return_value=[]
        ):
            result = report.render_trial_balance(
                account, {"a": ("Cash", "01")}, "IRR", [("a", Balance())],
                AccountLevel.GENERAL, frappe._dict(show_net_values=0), True,
            )
        self.assertIn("does not represent the whole company", result[2])

    def test_group_net_keeps_turnover_gross(self):
        account = {
            "g": AccountNode(None, True, AccountLevel.GENERAL),
            "a": AccountNode("g", False),
        }
        balance = Balance(*map(Decimal, ["5", "9", "12", "7", "17", "8"]))
        with patch.object(report, "_", side_effect=lambda text: text), patch.object(
            report.trial_balance, "get_columns", return_value=[{"fieldname": f} for f in report.AMOUNT_FIELDS]
        ):
            rows = report.render_trial_balance(
                account, {"g": ("Group", "01")}, "IRR", [("a", balance)],
                AccountLevel.GENERAL, frappe._dict(show_net_values=1), False,
            )[1]
        self.assertEqual((rows[0]["opening_debit"], rows[0]["opening_credit"]), (0, 4))
        self.assertEqual((rows[0]["debit"], rows[0]["credit"]), (12, 7))
        self.assertEqual((rows[0]["closing_debit"], rows[0]["closing_credit"]), (9, 0))

    def test_formats_only_change_columns_and_default_to_six(self):
        account = {"a": AccountNode(None, False, AccountLevel.GENERAL)}
        balances = [("a", Balance(*map(Decimal, ["5", "1", "12", "7", "17", "8"])))]
        columns = [{"fieldname": field} for field in report.AMOUNT_FIELDS]
        args = (account, {"a": ("Cash", "01")}, "IRR", balances, AccountLevel.GENERAL,
                frappe._dict(show_net_values=0), False)
        with patch.object(report, "_", side_effect=lambda text: text), patch.object(
            report.trial_balance, "get_columns", return_value=columns
        ):
            default = report.render_trial_balance(*args)
            for name, expected in report.FORMATS.items():
                actual = report.render_trial_balance(*args, name)
                self.assertEqual([c["fieldname"] for c in actual[0] if c["fieldname"] in report.AMOUNT_FIELDS], list(expected))
                self.assertEqual(actual[1], default[1])
            self.assertEqual([c["fieldname"] for c in default[0] if c["fieldname"] in report.AMOUNT_FIELDS], list(report.AMOUNT_FIELDS))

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
