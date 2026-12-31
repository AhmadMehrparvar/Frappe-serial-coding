"""Semantic Balance Sheet with ERPNext year-end logic and an analytical mode."""

from datetime import timedelta
from decimal import Decimal

import frappe
from erpnext.accounts.report.balance_sheet import balance_sheet as native_balance_sheet
from frappe import _

from hamers_item_coding.eiva_cfo_reporting.activity import analytical_filters, read_activity, summarize
from hamers_item_coding.eiva_cfo_reporting.desktop_trial_balance import (
    _company_accounts,
    _validate_filters,
    require_reporting,
)
from hamers_item_coding.eiva_cfo_reporting.semantic_levels import Balance, project_account_level

REPORT = "Eiva Semantic Balance Sheet"
ROOT_TYPES = ("Asset", "Liability", "Equity")
PROFIT_TYPES = ("Income", "Expense")
ZERO = Decimal(0)
PROFIT = "Provisional Profit / Loss (Credit)"
UNCLOSED = "Unclosed Fiscal Years Profit / Loss (Credit)"


def execute(filters=None):
    filters = filters or {}
    if filters.get("balance_sheet_view") in ("two_sided", "company_two_sided"):
        from hamers_item_coding.eiva_cfo_reporting.s09_balance_sheet import execute_two_sided

        return execute_two_sided(filters)
    if filters.get("balance_sheet_view"):
        frappe.throw(_("Invalid Balance Sheet view."))
    if "balance_sheet_view" in filters:
        filters = {key: value for key, value in filters.items() if key != "balance_sheet_view"}
    require_reporting(REPORT, filters)
    shared = analytical_filters(filters)
    native, level = _validate_filters({k: v for k, v in filters.items() if k not in shared.keys})
    accounts, labels, currency = _company_accounts(native.company)
    roots = dict(
        frappe.get_list(
            "Account",
            filters={"company": native.company},
            fields=["name", "root_type"],
            as_list=True,
            page_length=0,
        )
    )
    if shared.active:
        balances = summarize(read_activity(native, shared, accounts), native, native_closing=True)
        positions = {
            key: _position(
                value.opening_debit - value.opening_credit, value.closing_debit - value.closing_credit
            )
            for key, value in balances.items()
        }
        profits = {
            _("Selected income less expenses"): _negate(
                sum(
                    (value for account, value in positions.items() if roots[account] in PROFIT_TYPES),
                    Balance(),
                )
            )
        }
        message = _("Analytical Balance Sheet: these filters may describe only part of the company.")
    else:
        positions, profits, message = _native_positions(native, accounts, roots)

    rows = []
    equation = Balance()
    for root in ROOT_TYPES:
        selected = [(account, values) for account, values in positions.items() if roots[account] == root]
        projection = project_account_level(accounts, selected, level)
        sign = 1 if root == "Asset" else -1
        for account, values in sorted(projection.rows.items(), key=lambda item: labels[item[0]]):
            label, code = labels[account]
            row = _row(_(root), label, values, currency, sign, code)
            if shared.active:
                row["evidence_account"] = account
            rows.append(row)
        for missing, label in (
            (projection.missing, _("Uncovered: no level mapping ({0} accounts)")),
            (projection.ambiguous, _("Uncovered: ambiguous level mapping ({0} accounts)")),
        ):
            if missing:
                rows.append(
                    _row(
                        _(root), label.format(len(missing)), sum(missing.values(), Balance()), currency, sign
                    )
                )
        total = projection.covered_total + projection.uncovered_total
        rows.append(_row(_(root), _("Total"), total, currency, sign))
        equation += total
    for label, amount in profits.items():
        rows.append(_row(_("Profit / Loss"), label, amount, currency))
        equation += _negate(amount)
    difference_label = (
        _("Analytical difference (may result from filters)")
        if shared.active
        else _("Assets less liabilities, equity and profit")
    )
    rows.append(_row(_("Reconciliation"), difference_label, equation, currency))
    return _columns(), rows, message, None, None, True


def _native_positions(filters, accounts, roots):
    year_start = frappe.get_cached_value("Fiscal Year", filters.fiscal_year, "year_start_date")
    aliases = {_(name): name for name, account in accounts.items() if not account.is_group}
    if len(aliases) != sum(not account.is_group for account in accounts.values()):
        frappe.throw(_("Translated account names are not unique for this report."))

    def as_of(end):
        query = frappe._dict(
            company=filters.company,
            filter_based_on="Date Range",
            periodicity="Yearly",
            period_start_date=year_start,
            period_end_date=end,
            from_fiscal_year=filters.fiscal_year,
            to_fiscal_year=filters.fiscal_year,
            finance_book=filters.finance_book,
            include_default_book_entries=filters.include_default_book_entries,
            accumulated_values=1,
        )
        columns, rows, message, *_other = native_balance_sheet.execute(query)
        key = columns[-1]["fieldname"]
        known = {}
        unclosed = profit = ZERO
        for row in rows:
            account = row.get("account")
            if account in aliases and row.get("is_group") == 0:
                name = aliases[account]
                sign = 1 if roots[name] == "Asset" else -1
                known[name] = (sign * _amount(row, "opening_balance"), sign * _amount(row, key))
            elif account == f"'{_(UNCLOSED)}'":
                unclosed = _amount(row, key)
            elif account == f"'{_(PROFIT)}'":
                profit = _amount(row, key)
        return known, unclosed, profit, message

    ending, unclosed, profit, message = as_of(filters.to_date)
    if filters.from_date > year_start:
        previous, opening_unclosed, opening_profit, _message = as_of(filters.from_date - timedelta(days=1))
        starting = {account: value[1] for account, value in previous.items()}
    else:
        starting = {account: value[0] for account, value in ending.items()}
        opening_unclosed, opening_profit = unclosed, ZERO
    positions = {
        account: _position(starting.get(account, ZERO), ending.get(account, (ZERO, ZERO))[1])
        for account in starting.keys() | ending.keys()
    }
    return (
        positions,
        {_(UNCLOSED): _position(opening_unclosed, unclosed), _(PROFIT): _position(opening_profit, profit)},
        message,
    )


def _amount(row, key):
    return Decimal(str(row.get(key) or 0))


def _position(opening, ending):
    return Balance(opening_debit=opening, closing_debit=ending)


def _negate(value):
    return _position(-value.opening_debit, -value.closing_debit)


def _row(section, title, balance, currency, sign=1, code=None):
    opening, closing = sign * balance.opening_debit, sign * balance.closing_debit
    return {
        "section": section,
        "account_name": title,
        "account_number": code,
        "opening": float(opening),
        "movement": float(closing - opening),
        "ending": float(closing),
        "currency": currency,
    }


def _columns():
    return [
        {
            "fieldname": key,
            "label": label,
            "fieldtype": kind,
            "width": width,
            **({"options": "currency"} if kind == "Currency" else {}),
        }
        for key, label, kind, width in (
            ("section", _("Section"), "Data", 135),
            ("account_number", _("Account Number"), "Data", 115),
            ("account_name", _("Account"), "Data", 315),
            ("opening", _("Opening Balance"), "Currency", 125),
            ("movement", _("Period Movement"), "Currency", 125),
            ("ending", _("Ending Balance"), "Currency", 125),
            ("currency", _("Currency"), "Data", 80),
        )
    ]
