import unittest
from decimal import Decimal

from hamers_item_coding.eiva_cfo_reporting.semantic_levels import (
    AccountLevel,
    AccountNode,
    Balance,
    project_account_level,
)


class SemanticLevelTests(unittest.TestCase):

    def setUp(self):
        self.accounts = {
            "assets": AccountNode(None, True, AccountLevel.GROUP),
            "bank": AccountNode("assets", True, AccountLevel.GENERAL),
            "current": AccountNode("bank", True, AccountLevel.SUBSIDIARY),
            "detail-a": AccountNode("current", True, AccountLevel.FIXED_DETAIL_1),
            "bank-a": AccountNode("detail-a", False, AccountLevel.FIXED_DETAIL_2),
            "bank-b": AccountNode("current", False, AccountLevel.FIXED_DETAIL_1),
        }
        self.bank_a = Balance(
            opening_debit=Decimal(100),
            period_debit=Decimal(40),
            period_credit=Decimal(10),
            closing_debit=Decimal(130),
        )
        self.bank_b = Balance(
            opening_debit=Decimal(30),
            period_debit=Decimal(15),
            period_credit=Decimal(20),
            closing_debit=Decimal(25),
        )
        self.postings = [("bank-a", self.bank_a), ("bank-b", self.bank_b)]

    def test_rolls_up_uneven_branches_and_preserves_gross_movement(self):
        expected = Balance(
            opening_debit=Decimal(130),
            period_debit=Decimal(55),
            period_credit=Decimal(30),
            closing_debit=Decimal(155),
        )
        for level, row in ((AccountLevel.GENERAL, "bank"), (AccountLevel.SUBSIDIARY, "current")):
            with self.subTest(level=level):
                result = project_account_level(self.accounts, self.postings, level)
                self.assertEqual(result.rows, {row: expected})
                self.assertEqual(result.covered_total, expected)
                self.assertEqual(result.uncovered_total, Balance())

    def test_missing_level_is_reconciled_without_an_invented_account(self):
        result = project_account_level(self.accounts, self.postings, AccountLevel.FIXED_DETAIL_2)
        self.assertEqual(result.rows, {"bank-a": self.bank_a})
        self.assertEqual(result.missing, {"bank-b": self.bank_b})
        self.assertEqual(result.covered_total + result.uncovered_total, self.bank_a + self.bank_b)

    def test_ambiguous_level_keeps_its_balance_out_of_the_mapped_total(self):
        self.accounts["detail-a"] = AccountNode("current", True, AccountLevel.GENERAL)
        result = project_account_level(self.accounts, self.postings, AccountLevel.GENERAL)
        self.assertEqual(result.rows, {"bank": self.bank_b})
        self.assertEqual(result.ambiguous, {"bank-a": self.bank_a})
        self.assertEqual(result.uncovered_total, self.bank_a)

    def test_duplicate_and_group_balances_are_rejected(self):
        with self.assertRaisesRegex(ValueError, "Duplicate posting account"):
            project_account_level(self.accounts, self.postings * 2, AccountLevel.GROUP)
        with self.assertRaisesRegex(ValueError, "Expected a posting account"):
            project_account_level(self.accounts, [("assets", self.bank_a)], AccountLevel.GROUP)

    def test_incomplete_or_cyclic_tree_is_rejected(self):
        self.accounts["assets"] = AccountNode("unknown", True, AccountLevel.GROUP)
        with self.assertRaisesRegex(ValueError, "Missing ancestor"):
            project_account_level(self.accounts, self.postings, AccountLevel.GROUP)
        self.accounts["assets"] = AccountNode("bank", True, AccountLevel.GROUP)
        with self.assertRaisesRegex(ValueError, "Cycle"):
            project_account_level(self.accounts, self.postings, AccountLevel.GROUP)
