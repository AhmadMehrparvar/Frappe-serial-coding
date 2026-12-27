"""Desk adapter for the ERPNext Trial Balance."""

from datetime import date
from decimal import Decimal

import frappe
from erpnext.accounts.report.trial_balance import trial_balance
from frappe import _
from frappe.desk.query_report import get_report_doc
from frappe.desk.reportview import build_match_conditions
from frappe.permissions import get_user_permissions
from frappe.utils import cint, getdate

from hamers_item_coding.eiva_cfo_reporting.semantic_levels import (
    AccountLevel,
    AccountNode,
    Balance,
    project_account_level,
)

REPORT = "Eiva Semantic Trial Balance"
SETTINGS = "Eiva CFO Reporting Settings"
AMOUNT_FIELDS = ("opening_debit", "opening_credit", "debit", "credit", "closing_debit", "closing_credit")
FORMATS = {"two": AMOUNT_FIELDS[4:], "four": AMOUNT_FIELDS[2:], "six": AMOUNT_FIELDS}
REPORT_FILTERS = {
    "trial_balance_format",
    "company",
    "fiscal_year",
    "from_date",
    "to_date",
    "account_level",
    "finance_book",
    "include_default_book_entries",
    "show_net_values",
    "with_period_closing_entry_for_opening",
    "with_period_closing_entry_for_current_period",
    "show_unclosed_fy_pl_balances",
    "translate_data",
}


def execute(filters: dict | None = None):
    from hamers_item_coding.eiva_cfo_reporting.activity import analytical_filters, read_activity, summarize

    filters = filters or {}
    require_reporting(REPORT, filters)
    display_format = filters.get("trial_balance_format") or "six"
    if not isinstance(display_format, str) or display_format not in FORMATS:
        frappe.throw(_("Select a valid Trial Balance Format."))
    shared = analytical_filters(filters)
    native_filters, level = _validate_filters({k: v for k, v in filters.items() if k not in shared.keys})
    accounts, labels, currency = _company_accounts(native_filters.company)
    if shared.active:
        posting_balances = summarize(read_activity(native_filters, shared, accounts), native_filters).items()
    else:
        _native_columns, native_rows = trial_balance.execute(native_filters)
        posting_balances = [
            (row["account"], Balance(*(Decimal(str(row[field])) for field in AMOUNT_FIELDS)))
            for row in native_rows or []
            if row.get("account") and "is_group_account" in row and not row["is_group_account"]
        ]
    return render_trial_balance(
        accounts, labels, currency, posting_balances, level, native_filters, shared.active, display_format
    )


def require_reporting(report_name, filters):
    get_report_doc(report_name)
    if not cint(frappe.db.get_single_value(SETTINGS, "enabled")):
        frappe.throw(_("Eiva CFO Reporting is disabled on this site."), frappe.PermissionError)
    _require_ledger_scope(_required_text(filters, "company", _("Company")))


def render_trial_balance(accounts, labels, currency, posting_balances, level, native_filters, analytical, display_format="six"):
    projection = project_account_level(accounts, posting_balances, level)

    def report_row(label, balance, account_number=None, *, group=False):
        opening = (balance.opening_debit, balance.opening_credit)
        closing = (balance.closing_debit, balance.closing_credit)
        if group and native_filters.show_net_values:
            opening = _net(*opening)
            closing = _net(*closing)
        amounts = (*opening, balance.period_debit, balance.period_credit, *closing)
        return {
            "account_name": label,
            "account_number": account_number,
            "currency": currency,
            **dict(zip(AMOUNT_FIELDS, map(float, amounts), strict=True)),
        }

    rows = []
    for account, balance in sorted(projection.rows.items(), key=lambda item: labels[item[0]]):
        row = report_row(labels[account][0], balance, labels[account][1], group=accounts[account].is_group)
        if analytical:
            row["evidence_account"] = account
        rows.append(row)
    rows.append(report_row(_("Covered total (posting accounts)"), projection.covered_total))
    for entries, label in (
        (projection.missing, _("Uncovered: no level mapping ({0} accounts)")),
        (projection.ambiguous, _("Uncovered: ambiguous level mapping ({0} accounts)")),
    ):
        if entries:
            rows.append(report_row(label.format(len(entries)), sum(entries.values(), Balance())))
    rows.append(
        report_row(_("Total (posting accounts)"), projection.covered_total + projection.uncovered_total)
    )

    columns = [
        {"fieldname": "account_number", "label": _("Account Number"), "fieldtype": "Data", "width": 120},
        {"fieldname": "account_name", "label": _("Account"), "fieldtype": "Data", "width": 290},
        *(column for column in trial_balance.get_columns() if column["fieldname"] in FORMATS[display_format]),
        {"fieldname": "currency", "label": _("Currency"), "fieldtype": "Data", "width": 85},
    ]
    message = (
        _("Analytical opening and activity use the same selected filters. A filtered subset may not balance and does not represent the whole company.")
        if analytical
        else None
    )
    return columns, rows, message, None, None, True


def _validate_filters(filters):
    if filters.keys() - REPORT_FILTERS:
        frappe.throw(_("This report received an unsupported filter."))
    company = _required_text(filters, "company", _("Company"))
    fiscal_year = _required_text(filters, "fiscal_year", _("Fiscal Year"))
    frappe.has_permission("Fiscal Year", "select", fiscal_year, throw=True)
    year = frappe.get_doc("Fiscal Year", fiscal_year)
    if year.disabled or (year.companies and company not in {row.company for row in year.companies}):
        frappe.throw(_("Select an enabled fiscal year for this company."))
    try:
        start = date.fromisoformat(_required_text(filters, "from_date", _("From Date")))
        end = date.fromisoformat(_required_text(filters, "to_date", _("To Date")))
        level = AccountLevel(_required_text(filters, "account_level", _("Account Level")))
    except ValueError:
        frappe.throw(_("Select valid dates and an account level."))
    if not getdate(year.year_start_date) <= start <= end <= getdate(year.year_end_date):
        frappe.throw(_("The date range must be ordered and fall within the fiscal year."))

    finance_book = filters.get("finance_book")
    if finance_book:
        finance_book = _required_text(filters, "finance_book", _("Finance Book"))
        frappe.has_permission("Finance Book", "select", finance_book, throw=True)
    return frappe._dict(
        company=company,
        fiscal_year=fiscal_year,
        from_date=start,
        to_date=end,
        finance_book=finance_book,
        include_default_book_entries=_checked(filters, "include_default_book_entries"),
        show_net_values=_checked(filters, "show_net_values"),
        show_group_accounts=0,
        with_period_closing_entry_for_opening=_checked(filters, "with_period_closing_entry_for_opening"),
        with_period_closing_entry_for_current_period=_checked(
            filters, "with_period_closing_entry_for_current_period"
        ),
        show_unclosed_fy_pl_balances=_checked(filters, "show_unclosed_fy_pl_balances"),
    ), level


def _require_ledger_scope(company):
    frappe.has_permission("Company", "select", company, throw=True)
    trial_balance.validate_company_permission(company)
    # Native posting and closing snapshots cannot be assumed to share every row restriction.
    # The initial report supports users with complete ledger access within their allowed companies.
    restrictions = get_user_permissions(frappe.session.user)
    if set(restrictions) - {"Company"}:
        frappe.throw(
            _("This report requires full ledger access within the selected company."), frappe.PermissionError
        )
    source_fields = {
        "Account": {"account_name", "account_number", "parent_account", "is_group", "company", "root_type"},
        "GL Entry": {"account", "debit", "credit", "company", "finance_book", "posting_date"},
        "Account Closing Balance": {"account", "debit", "credit", "company", "finance_book"},
    }
    for doctype, fields in source_fields.items():
        frappe.has_permission(doctype, "read", throw=True)
        if build_match_conditions(doctype):
            frappe.throw(
                _("This report is unavailable with row-restricted ledger access."), frappe.PermissionError
            )
        if frappe.get_hooks("has_permission").get(doctype):
            frappe.throw(
                _("This report cannot verify custom ledger permissions on this site."), frappe.PermissionError
            )
        meta = frappe.get_meta(doctype)
        if any(field.permlevel or field.get("mask") for field in meta.fields if field.fieldname in fields):
            frappe.throw(
                _("This report cannot verify custom ledger field permissions on this site."),
                frappe.PermissionError,
            )


def _company_accounts(company):
    records = frappe.get_list(
        "Account",
        filters={"company": company},
        page_length=0,
        fields=["name", "parent_account", "is_group", "account_name", "account_number"],
    )
    levels = {}
    for row in frappe.get_single(SETTINGS).account_levels:
        if row.account in levels:
            frappe.throw(_("Remove duplicate account mappings in Eiva CFO Reporting Settings."))
        levels[row.account] = AccountLevel(row.account_level)
    accounts = {
        row.name: AccountNode(row.parent_account, bool(row.is_group), levels.get(row.name)) for row in records
    }
    labels = {row.name: (row.account_name or row.name, row.account_number or "") for row in records}
    return accounts, labels, frappe.get_cached_value("Company", company, "default_currency")


def _required_text(filters, key, label):
    value = filters.get(key)
    if not isinstance(value, str) or not value.strip():
        frappe.throw(_("Select {0}.").format(label))
    return value.strip()


def _checked(filters, key):
    value = filters.get(key)
    if value not in (None, "", 0, 1, "0", "1"):
        frappe.throw(_("Invalid checkbox value."))
    return cint(value)


def _net(debit, credit):
    return max(debit - credit, Decimal(0)), max(credit - debit, Decimal(0))
