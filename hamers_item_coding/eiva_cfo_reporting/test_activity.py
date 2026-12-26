import unittest

from hamers_item_coding.eiva_cfo_reporting.account_ledgers import selected_path
from hamers_item_coding.eiva_cfo_reporting.activity import number_range
from hamers_item_coding.eiva_cfo_reporting.semantic_levels import AccountLevel, AccountNode


class FinancialFilterTests(unittest.TestCase):
    def test_source_series_is_numeric_inclusive_and_prefix_bound(self):
        lookup = number_range("JE-2026-009", "JE-2026-010", series=True)
        self.assertTrue(lookup.contains("JE-2026-009"))
        self.assertTrue(lookup.contains("JE-2026-10"))
        self.assertFalse(lookup.contains("JE-2026-011"))
        self.assertFalse(lookup.contains("JE-2025-009"))
        self.assertFalse(lookup.contains("JV-2026-010"))

    def test_number_ranges_reject_ambiguity_and_inversion(self):
        with self.assertRaises(ValueError):
            number_range("JV-009", "PE-010", series=True)
        with self.assertRaises(ValueError):
            number_range("010", "9")
        self.assertTrue(number_range("09", "10").contains("0009"))

    def test_ledger_path_skips_unselected_levels_and_reports_gaps(self):
        accounts = {
            "g": AccountNode(None, True, AccountLevel.GENERAL),
            "s": AccountNode("g", True, AccountLevel.SUBSIDIARY),
            "d2": AccountNode("s", False, AccountLevel.FIXED_DETAIL_2),
        }
        keys = {AccountLevel.GENERAL, AccountLevel.FIXED_DETAIL_2}
        self.assertEqual(selected_path(accounts, "d2", keys), (("g", "d2"), False))
        keys.add(AccountLevel.FIXED_DETAIL_1)
        self.assertEqual(selected_path(accounts, "d2", keys), (("g", "d2"), True))
