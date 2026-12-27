"""Read an authorized GL population for the analytical report modes."""

import re
from collections import defaultdict
from dataclasses import dataclass
from decimal import Decimal

import frappe
from erpnext.accounts.doctype.accounting_dimension.accounting_dimension import get_accounting_dimensions
from frappe import _

from hamers_item_coding.eiva_cfo_reporting.semantic_levels import AccountLevel, Balance, account_path
from hamers_item_coding.eiva_cfo_reporting.voucher_subtypes import resolve_subtype

FILTER_KEYS = frozenset(
    {
        "account_scope",
        "cost_center",
        "project",
        "dimension_field",
        "dimension_value",
        "dimensions",
        "voucher_type",
        "voucher_subtype",
        "voucher_category",
        "voucher_from",
        "voucher_to",
        "ledger_from",
        "ledger_to",
    }
)
GL_FIELDS = (
    "name",
    "account",
    "posting_date",
    "creation",
    "debit",
    "credit",
    "is_opening",
    "voucher_type",
    "voucher_subtype",
    "voucher_no",
    "voucher_detail_no",
    "party_type",
    "party",
)
ROW_LIMIT = 50000
ZERO = Decimal(0)
SERIES = re.compile(r"(.*?[^0-9])([0-9]+)")


@dataclass(frozen=True)
class NumberRange:
    lower: int
    upper: int
    prefix: str = ""

    def contains(self, value):
        value = value or ""
        if not value.startswith(self.prefix):
            return False
        suffix = value[len(self.prefix) :]
        return (
            suffix.isascii()
            and suffix.isdecimal()
            and len(suffix) <= 24
            and self.lower <= int(suffix) <= self.upper
        )


@dataclass(frozen=True)
class AnalyticalFilters:
    values: dict
    series: NumberRange | None
    ledger: NumberRange | None
    keys = FILTER_KEYS

    @property
    def active(self):
        return bool(self.values)


def analytical_filters(filters, *, allow_ledger=False):
    values = {key: filters[key] for key in FILTER_KEYS if filters.get(key) not in (None, "", [], {})}
    for key, value in values.items():
        if key != "dimensions" and (not isinstance(value, str) or not value.strip() or len(value) > 140):
            frappe.throw(_("Invalid financial report filter: {0}").format(key))
    try:
        series = number_range(values.get("voucher_from"), values.get("voucher_to"), series=True)
        ledger = number_range(values.get("ledger_from"), values.get("ledger_to"))
    except ValueError as error:
        frappe.throw(_(str(error)))
    if series and not values.get("voucher_type"):
        frappe.throw(_("Select one voucher type for a source document series range."))
    if ledger and not allow_ledger:
        frappe.throw(_("The ledger number range is available only in Account Ledgers."))
    return AnalyticalFilters(values, series, ledger)


def number_range(start, end, *, series=False):
    if not start and not end:
        return None
    if series:
        matches = [SERIES.fullmatch(value or "") for value in (start, end)]
        if not all(matches) or matches[0][1] != matches[1][1]:
            raise ValueError("Enter both endpoints from the same source document series.")
        prefix, start, end = matches[0][1], matches[0][2], matches[1][2]
    else:
        prefix = ""
    if not all(
        value and len(value) <= 24 and value.isascii() and value.isdecimal() for value in (start, end)
    ):
        raise ValueError("Enter both numeric range endpoints.")
    if int(start) > int(end):
        raise ValueError("The start of the number range must not exceed its end.")
    return NumberRange(int(start), int(end), prefix)


def dimension_fields():
    result = {"cost_center": "Cost Center", "project": "Project"}
    result.update(
        {
            d.fieldname: d.document_type
            for d in get_accounting_dimensions(as_list=False)
            if d.document_type != "Finance Book"
        }
    )
    meta = frappe.get_meta("GL Entry")
    return {
        key: doctype
        for key, doctype in result.items()
        if (df := meta.get_field(key))
        and df.fieldtype == "Link"
        and df.options == doctype
        and not df.permlevel
        and not df.get("mask")
    }


def read_activity(filters, shared, accounts, *, extra_fields=(), detailed=False):
    """Use the same predicates for opening and period. Never read a closing snapshot here."""
    values = shared.values
    conditions = {"company": filters.company, "is_cancelled": 0, "posting_date": ("<=", filters.to_date)}
    for key in ("voucher_type",):
        if values.get(key):
            conditions[key] = values[key]

    if scope := values.get("account_scope"):
        if scope not in accounts:
            frappe.throw(_("Select an account from the report company."))
        conditions["account"] = (
            "in",
            [
                leaf
                for leaf, node in accounts.items()
                if not node.is_group and scope in account_path(accounts, leaf)
            ],
        )
        if not conditions["account"][1]:
            return []

    if selected := _dimension_values(values):
        allowed = dimension_fields()
        for field, names in selected.items():
            if field not in allowed:
                frappe.throw(_("Select an active accounting dimension."))
            conditions[field] = ("in", _dimension_members(allowed[field], names))

    # Blank finance-book rows always participate in the selected book.
    book = filters.finance_book
    if filters.include_default_book_entries:
        default = frappe.get_cached_value("Company", filters.company, "default_finance_book")
        if book and default and book != default:
            frappe.throw(_("To use a different finance book, please uncheck 'Include Default FB Entries'"))
        book = book or default
    book_filter = [["finance_book", "is", "not set"]]
    if book:
        book_filter.append(["finance_book", "=", book])

    meta = frappe.get_meta("GL Entry")
    fields = [
        "name",
        "account",
        "posting_date",
        "creation",
        "debit",
        "credit",
        "is_opening",
        "voucher_type",
        "voucher_subtype",
        "voucher_no",
    ]
    if detailed:
        fields.extend(field for field in GL_FIELDS if field not in fields and meta.has_field(field))
    fields.extend(field for field in extra_fields if field not in fields)
    for field in fields:
        if (df := meta.get_field(field)) and (df.permlevel or df.get("mask")):
            frappe.throw(
                _("This report cannot verify custom ledger field permissions on this site."),
                frappe.PermissionError,
            )
    rows = frappe.get_list(
        "GL Entry",
        filters=conditions,
        or_filters=book_filter,
        fields=fields,
        order_by="posting_date asc, creation asc, name asc",
        page_length=ROW_LIMIT + 1,
    )
    if len(rows) > ROW_LIMIT:
        frappe.throw(_("Too many ledger rows for this report. Narrow the date range or filters."))

    settings = frappe.get_single("Eiva CFO Reporting Settings")
    category = values.get("voucher_category")
    members = {
        (row.voucher_type, row.voucher_subtype)
        for row in settings.get("voucher_categories", [])
        if row.category == category
    }
    if category and not members:
        frappe.throw(_("The selected voucher category has no approved mappings."))
    ledger_numbers = {
        row.account: row.ledger_number for row in settings.account_levels if row.get("ledger_number")
    }
    account_numbers = (
        dict(
            frappe.get_list(
                "Account",
                filters={"company": filters.company},
                fields=["name", "account_number"],
                as_list=True,
                page_length=0,
            )
        )
        if shared.ledger
        else {}
    )
    year_start = frappe.get_cached_value("Fiscal Year", filters.fiscal_year, "year_start_date")
    paths = {}
    subtype_cache = {}
    filtered = []
    for row in rows:
        if category and row.voucher_type not in {doctype for doctype, _ in members}:
            continue
        if category or values.get("voucher_subtype"):
            subtype = resolve_subtype(row, subtype_cache)
        else:
            subtype = row.voucher_subtype
        if values.get("voucher_subtype") and subtype != values["voucher_subtype"]:
            continue
        if category and (row.voucher_type, subtype) not in members:
            continue
        if shared.series and (row.posting_date < year_start or not shared.series.contains(row.voucher_no)):
            continue
        if row.account not in accounts or accounts[row.account].is_group:
            frappe.throw(_("The selected ledger contains an unsupported posting account."))
        if shared.ledger:
            if row.account not in paths:
                paths[row.account] = [
                    node
                    for node in account_path(accounts, row.account)
                    if accounts[node].level == AccountLevel.GENERAL
                ]
            matches = paths[row.account]
            if len(matches) != 1:
                frappe.throw(
                    _("The ledger range requires approved numbers for every eligible General Account.")
                )
            number = ledger_numbers.get(matches[0]) or account_numbers.get(matches[0])
            if not number or not number.isascii() or not number.isdecimal():
                frappe.throw(
                    _("The ledger range requires approved numbers for every eligible General Account.")
                )
            if not shared.ledger.contains(number):
                continue
        filtered.append(row)
    return filtered


def split_activity(rows, filters, *, native_closing=False):
    ignore_opening = frappe.db.get_single_value("Accounts Settings", "ignore_is_opening_check_for_reporting")
    for row in rows:
        opening = row.posting_date < filters.from_date or (not ignore_opening and row.is_opening == "Yes")
        if row.voucher_type == "Period Closing Voucher" and not native_closing:
            flag = (
                "with_period_closing_entry_for_opening"
                if opening
                else "with_period_closing_entry_for_current_period"
            )
            if not filters.get(flag):
                continue
        yield row, opening


def summarize(rows, filters, *, native_closing=False):
    totals = defaultdict(Balance)
    for row, opening in split_activity(rows, filters, native_closing=native_closing):
        totals[row.account] += posting_balance(row, opening)
    if filters.show_net_values:
        return {account: net_balance(value) for account, value in totals.items()}
    return dict(totals)


def posting_balance(row, opening):
    debit, credit = Decimal(str(row.debit)), Decimal(str(row.credit))
    return Balance(
        debit if opening else ZERO,
        credit if opening else ZERO,
        ZERO if opening else debit,
        ZERO if opening else credit,
        debit,
        credit,
    )


def net_balance(value):
    opening = value.opening_debit - value.opening_credit
    closing = value.closing_debit - value.closing_credit
    return Balance(
        max(opening, ZERO),
        max(-opening, ZERO),
        value.period_debit,
        value.period_credit,
        max(closing, ZERO),
        max(-closing, ZERO),
    )


def _dimension_values(values):
    selected = frappe.parse_json(values.get("dimensions")) or {}
    if not isinstance(selected, dict):
        frappe.throw(_("Invalid accounting dimension filters."))
    selected = selected.copy()
    for field in ("cost_center", "project"):
        if name := values.get(field):
            _add_dimension(selected, field, name)
    field, name = values.get("dimension_field"), values.get("dimension_value")
    if bool(field) != bool(name):
        frappe.throw(_("Select both an accounting dimension field and its value."))
    if field:
        _add_dimension(selected, field, name)
    return selected


def _add_dimension(selected, field, name):
    if field in selected and selected[field] not in (name, [name]):
        frappe.throw(_("An accounting dimension was specified twice with different values."))
    selected[field] = name


def _dimension_members(doctype, names):
    if isinstance(names, str):
        names = [names]
    if (
        not isinstance(names, list)
        or not names
        or len(names) > 100
        or not all(isinstance(n, str) and n for n in names)
    ):
        frappe.throw(_("Select valid accounting dimension values."))
    if not frappe.get_meta(doctype).is_tree:
        for name in names:
            frappe.has_permission(doctype, "select", name, throw=True)
        return names
    result = set()
    for name in names:
        frappe.has_permission(doctype, "select", name, throw=True)
        left, right = frappe.db.get_value(doctype, name, ["lft", "rgt"])
        result.update(
            frappe.get_list(
                doctype, filters={"lft": (">=", left), "rgt": ("<=", right)}, pluck="name", page_length=0
            )
        )
    return sorted(result)
