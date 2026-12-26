"""Read paged source evidence for a mapped analytical summary row."""

import frappe
from frappe import _

from hamers_item_coding.eiva_cfo_reporting import account_ledgers, balance_sheet, desktop_trial_balance
from hamers_item_coding.eiva_cfo_reporting.activity import analytical_filters, read_activity, split_activity
from hamers_item_coding.eiva_cfo_reporting.semantic_levels import account_path

PAGE_SIZE = 50


@frappe.whitelist(methods=["GET"])
def get_postings(report_name: str, filters: str, account: str, segment: str, offset: int = 0):
    if report_name not in (desktop_trial_balance.REPORT, balance_sheet.REPORT):
        frappe.throw(_("Select an analytical finance report."))
    if segment not in ("opening", "period") or offset < 0:
        frappe.throw(_("Invalid posting evidence page."))
    values = frappe.parse_json(filters)
    if not isinstance(values, dict):
        frappe.throw(_("Invalid financial report filters."))
    desktop_trial_balance.require_reporting(report_name, values)
    shared = analytical_filters(values)
    if not shared.active:
        frappe.throw(
            _(
                "Source evidence is available for analytical results. Native opening can use a closing snapshot."
            )
        )
    native, level = desktop_trial_balance._validate_filters(
        {k: v for k, v in values.items() if k not in shared.keys}
    )
    accounts, _labels, _currency = desktop_trial_balance._company_accounts(native.company)
    if account not in accounts or accounts[account].level != level:
        frappe.throw(_("Select a mapped account at the report level."))

    rows = read_activity(native, shared, accounts, detailed=True)
    candidates = {}
    evidence = []
    count = 0
    access = {}
    for row, opening in split_activity(rows, native, native_closing=report_name == balance_sheet.REPORT):
        if opening != (segment == "opening"):
            continue
        if row.account not in candidates:
            candidates[row.account] = [
                node for node in account_path(accounts, row.account) if accounts[node].level == level
            ]
        if candidates[row.account] != [account]:
            continue
        count += 1
        if count <= offset:
            continue
        if len(evidence) == PAGE_SIZE:
            return {"rows": evidence, "next_offset": offset + PAGE_SIZE}
        entry = {
            "gl_entry": row.name,
            "account": row.account,
            "posting_date": row.posting_date,
            "debit": row.debit,
            "credit": row.credit,
        }
        account_ledgers._add_source(entry, row, access)
        evidence.append(entry)
    return {"rows": evidence, "next_offset": None}
