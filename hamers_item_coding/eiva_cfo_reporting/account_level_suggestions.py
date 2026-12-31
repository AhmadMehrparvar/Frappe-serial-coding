"""Read-only proposals for reviewed account-level mappings."""

import frappe
from frappe import _

SETTINGS = "Eiva CFO Reporting Settings"
COMPANY = "هامرزپلاسما"
# These business rules apply only when both the title and parent match.
RULES = {
    "111": ("دارایی‌های ثابت مشهود", "11", "general"),
    "1111": ("زمین و ساختمان", "111", "subsidiary"),
    "111101": ("زمین", "1111", "fixed_detail_1"),
    "111102": ("ساختمان و تأسیسات", "1111", "fixed_detail_1"),
}


@frappe.whitelist(methods=["GET"])
def suggest_account_levels(company: str) -> list[dict]:
    if not isinstance(company, str) or not company.strip():
        frappe.throw(_("Select a company."))
    frappe.has_permission(SETTINGS, "write", throw=True)
    frappe.has_permission("Company", "read", company, throw=True)
    frappe.has_permission("Account", "read", throw=True)
    accounts = frappe.get_list(
        "Account", filters={"company": company},
        fields=["name", "account_name", "account_number", "parent_account"],
        order_by="account_number asc", page_length=0,
    )
    return classify_accounts(company, accounts)


def classify_accounts(company, accounts):
    by_name = {row.name: row for row in accounts}
    result = []
    for row in accounts:
        rule = RULES.get(row.account_number) if company == COMPANY else None
        parent = by_name.get(row.parent_account)
        level = ""
        if rule and row.account_name == rule[0] and parent and parent.account_number == rule[1]:
            level = rule[2]
        result.append({"account": row.name, "account_number": row.account_number or "", "account_level": level})
    return result
