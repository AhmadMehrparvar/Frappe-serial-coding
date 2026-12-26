"""Selected account levels with optional floating detail and posting evidence."""

from collections import defaultdict

import frappe
from frappe import _

from hamers_item_coding.eiva_cfo_reporting.activity import (
    analytical_filters,
    dimension_fields,
    net_balance,
    posting_balance,
    read_activity,
    split_activity,
)
from hamers_item_coding.eiva_cfo_reporting.desktop_trial_balance import (
    AMOUNT_FIELDS,
    _checked,
    _company_accounts,
    _validate_filters,
    require_reporting,
)
from hamers_item_coding.eiva_cfo_reporting.semantic_levels import AccountLevel, Balance, account_path

REPORT = "Eiva Account Ledgers"


def execute(filters=None):
    filters = filters or {}
    require_reporting(REPORT, filters)
    shared = analytical_filters(filters, allow_ledger=True)
    fields = {"account_levels", "floating_axis", "show_details"} | shared.keys
    native, _level = _validate_filters(
        {k: v for k, v in filters.items() if k not in fields} | {"account_level": "general"}
    )
    levels, floating = _selected_levels(filters.get("account_levels"))
    axis = filters.get("floating_axis") if floating else None
    dimensions = dimension_fields() if floating else {}
    if floating and (not isinstance(axis, str) or (axis != "party" and axis not in dimensions)):
        frappe.throw(_("Select Party or an active accounting dimension for floating detail."))
    show_details = _checked(filters, "show_details")
    accounts, labels, currency = _company_accounts(native.company)
    extra = ("party_type", "party") if axis == "party" else (axis,) if axis else ()
    activity = read_activity(native, shared, accounts, extra_fields=extra, detailed=bool(show_details))
    buckets = defaultdict(Balance)
    moves = defaultdict(list)
    leaf_totals = defaultdict(Balance)
    children = defaultdict(dict)
    paths = {}
    gaps = set()
    readable_floating_values = set()

    for row, opening in split_activity(activity, native):
        if row.account not in paths:
            paths[row.account] = selected_path(accounts, row.account, levels)
        path, uncovered = paths[row.account]
        keys = tuple(("account", account) for account in path)
        if uncovered:
            gaps.add(row.account)
            keys += (("exception", ""),)
        if axis:
            keys += (_floating_key(row, axis, dimensions.get(axis), readable_floating_values),)
        value = posting_balance(row, opening)
        leaf_totals[row.account] += value
        for index in range(1, len(keys) + 1):
            prefix = keys[:index]
            children[prefix[:-1]][prefix] = None
            buckets[prefix] += value
        if show_details:
            moves[keys].append((row, opening, value))

    rows = []
    readable_vouchers = {}

    def append_children(prefix):
        for key in sorted(children[prefix]):
            label, code = _label(key[-1], labels)
            balance = net_balance(buckets[key]) if native.show_net_values else buckets[key]
            record = _record(label, balance, currency, len(prefix))
            record["account_number"] = code
            rows.append(record)
            append_children(key)
            running = balance.opening_debit - balance.opening_credit
            for entry, opening, amount in moves.get(key, []):
                if not opening:
                    running += amount.period_debit - amount.period_credit
                evidence = _record(
                    _("Opening entry") if opening else _("Posting"), amount, currency, len(key)
                )
                evidence.update(
                    posting_date=entry.posting_date,
                    posting_account=entry.account,
                    running_balance=None if opening else float(running),
                    gl_entry=entry.name,
                )
                _add_source(evidence, entry, readable_vouchers)
                rows.append(evidence)

    append_children(())
    covered = uncovered = Balance()
    for account, amounts in leaf_totals.items():
        value = net_balance(amounts) if native.show_net_values else amounts
        if account in gaps:
            uncovered += value
        else:
            covered += value
    rows.append(_record(_("Covered total (posting accounts)"), covered, currency, 0))
    if gaps:
        rows.append(_record(_("Uncovered account level"), uncovered, currency, 0))
    rows.append(_record(_("Total (posting accounts)"), covered + uncovered, currency, 0))
    message = _("Opening and activity use the same selected ledger filters.")
    if gaps:
        message += " " + _("Uncovered account levels: {0} posting accounts.").format(len(gaps))
    return _columns(show_details), rows, message, None, None, True


def selected_path(accounts, leaf, levels):
    """Keep the selected ancestors in tree order and flag incomplete or ambiguous paths."""
    path = account_path(accounts, leaf)[::-1]
    matches = {level: [node for node in path if accounts[node].level == level] for level in levels}
    unique = {nodes[0] for nodes in matches.values() if len(nodes) == 1}
    return tuple(node for node in path if node in unique), any(len(nodes) != 1 for nodes in matches.values())


def _selected_levels(value):
    selected = frappe.parse_json(value) if isinstance(value, str) and value.startswith("[") else value
    if not isinstance(selected, list) or not selected or not all(isinstance(item, str) for item in selected):
        frappe.throw(_("Select at least one ledger level."))
    try:
        levels = {AccountLevel(level) for level in selected if level != "floating"}
    except ValueError:
        frappe.throw(_("Select supported ledger levels."))
    if AccountLevel.GROUP in levels:
        frappe.throw(_("Select General Account, Subsidiary Account, Fixed Detail or Floating Detail."))
    return levels, "floating" in selected


def _floating_key(row, axis, doctype, checked):
    if axis == "party":
        doctype, name = row.get("party_type"), row.get("party")
    else:
        name = row.get(axis)
    if not doctype or not name:
        return ("unspecified", "")
    if (doctype, name) not in checked:
        frappe.has_permission(doctype, "read", name, throw=True)
        checked.add((doctype, name))
    return ("party", doctype, name) if axis == "party" else ("dimension", axis, name)


def _label(key, labels):
    kind, *identity = key
    if kind == "account":
        return labels[identity[0]]
    if kind == "exception":
        return _("Uncovered account level"), None
    if kind == "unspecified":
        return _("Unspecified floating detail"), None
    if kind == "party":
        return f"{_(identity[0])} / {identity[1]}", None
    return identity[-1], None


def _record(label, balance, currency, indent):
    return {
        "account_name": label,
        "currency": currency,
        "indent": indent,
        **dict(
            zip(
                AMOUNT_FIELDS,
                (
                    float(balance.opening_debit),
                    float(balance.opening_credit),
                    float(balance.period_debit),
                    float(balance.period_credit),
                    float(balance.closing_debit),
                    float(balance.closing_credit),
                ),
                strict=True,
            )
        ),
    }


def _add_source(result, row, access):
    key = (row.voucher_type, row.voucher_no)
    if not all(key):
        return
    if key not in access:
        try:
            access[key] = frappe.has_permission(key[0], "read", key[1])
        except (frappe.DoesNotExistError, frappe.PermissionError):
            access[key] = False
    if access[key]:
        result.update(voucher_type=key[0], voucher_no=key[1], voucher_detail_no=row.get("voucher_detail_no"))


def _columns(details):
    from erpnext.accounts.report.trial_balance import trial_balance

    columns = [
        {"fieldname": "account_name", "label": _("Account"), "fieldtype": "Data", "width": 285},
        {"fieldname": "account_number", "label": _("Account Number"), "fieldtype": "Data", "width": 115},
        *(column for column in trial_balance.get_columns() if column["fieldname"] in AMOUNT_FIELDS),
        {"fieldname": "currency", "label": _("Currency"), "fieldtype": "Data", "width": 80},
    ]
    if details:
        for field, label, kind, options in (
            ("running_balance", _("Running Balance"), "Currency", "currency"),
            ("posting_date", _("Posting Date"), "Date", None),
            ("gl_entry", _("GL Entry"), "Link", "GL Entry"),
            ("posting_account", _("Posting Account"), "Link", "Account"),
            ("voucher_type", _("Voucher Type"), "Data", None),
            ("voucher_no", _("Voucher No"), "Dynamic Link", "voucher_type"),
            ("voucher_detail_no", _("Voucher Detail No"), "Data", None),
        ):
            columns.append(
                {"fieldname": field, "label": label, "fieldtype": kind, "options": options, "width": 135}
            )
    return columns
