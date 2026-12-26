"""Project authorized posting-account balances onto explicitly mapped levels."""

from collections.abc import Iterable, Mapping
from dataclasses import dataclass
from decimal import Decimal
from enum import StrEnum


class AccountLevel(StrEnum):
    GROUP = "group"
    GENERAL = "general"
    SUBSIDIARY = "subsidiary"
    FIXED_DETAIL_1 = "fixed_detail_1"
    FIXED_DETAIL_2 = "fixed_detail_2"


@dataclass(frozen=True, slots=True)
class AccountNode:
    parent: str | None
    is_group: bool
    level: AccountLevel | None = None


@dataclass(frozen=True, slots=True)
class Balance:
    opening_debit: Decimal = Decimal(0)
    opening_credit: Decimal = Decimal(0)
    period_debit: Decimal = Decimal(0)
    period_credit: Decimal = Decimal(0)
    closing_debit: Decimal = Decimal(0)
    closing_credit: Decimal = Decimal(0)

    def __add__(self, other: "Balance") -> "Balance":
        return Balance(
            self.opening_debit + other.opening_debit,
            self.opening_credit + other.opening_credit,
            self.period_debit + other.period_debit,
            self.period_credit + other.period_credit,
            self.closing_debit + other.closing_debit,
            self.closing_credit + other.closing_credit,
        )


@dataclass(frozen=True, slots=True)
class LevelProjection:
    rows: dict[str, Balance]
    missing: dict[str, Balance]
    ambiguous: dict[str, Balance]
    covered_total: Balance
    uncovered_total: Balance


def project_account_level(
    accounts: Mapping[str, AccountNode],
    posting_balances: Iterable[tuple[str, Balance]],
    level: AccountLevel,
) -> LevelProjection:
    """Sum each authorized leaf once. The caller supplies one company and one currency."""
    level = AccountLevel(level)
    rows: dict[str, Balance] = {}
    missing: dict[str, Balance] = {}
    ambiguous: dict[str, Balance] = {}
    covered_total = uncovered_total = Balance()
    seen: set[str] = set()

    for leaf, balance in posting_balances:
        if leaf in seen:
            raise ValueError(f"Duplicate posting account: {leaf}")
        if leaf not in accounts or accounts[leaf].is_group:
            raise ValueError(f"Expected a posting account: {leaf}")
        seen.add(leaf)

        candidates = _matching_ancestors(accounts, leaf, level)
        if len(candidates) == 1:
            account = candidates[0]
            rows[account] = rows.get(account, Balance()) + balance
            covered_total += balance
        else:
            exceptions = ambiguous if candidates else missing
            exceptions[leaf] = balance
            uncovered_total += balance

    return LevelProjection(rows, missing, ambiguous, covered_total, uncovered_total)


def _matching_ancestors(accounts: Mapping[str, AccountNode], leaf: str, level: AccountLevel) -> list[str]:
    return [account for account in account_path(accounts, leaf) if accounts[account].level == level]


def account_path(accounts: Mapping[str, AccountNode], leaf: str) -> list[str]:
    """Return the validated path from the leaf to its root."""
    ordered = []
    path: set[str] = set()
    account: str | None = leaf
    while account:
        if account in path:
            raise ValueError(f"Cycle in account ancestry: {leaf}")
        node = accounts.get(account)
        if node is None:
            raise ValueError(f"Missing ancestor {account} for posting account {leaf}")
        if account != leaf and not node.is_group:
            raise ValueError(f"Non-group ancestor {account} for posting account {leaf}")
        path.add(account)
        ordered.append(account)
        account = node.parent
    return ordered
