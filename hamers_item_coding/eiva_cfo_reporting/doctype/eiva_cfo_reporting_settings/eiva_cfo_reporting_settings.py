import frappe
from frappe import _
from frappe.model.document import Document

from hamers_item_coding.eiva_cfo_reporting.voucher_subtypes import validate_mapping


class EivaCFOReportingSettings(Document):
    def validate(self):
        seen = set()
        numbers = set()
        for row in self.account_levels:
            if row.account in seen:
                frappe.throw(_("Map each account only once. Duplicate account: {0}").format(row.account))
            seen.add(row.account)
            if number := row.get("ledger_number"):
                if (
                    row.account_level != "general"
                    or len(number) > 24
                    or not number.isascii()
                    or not number.isdecimal()
                ):
                    frappe.throw(_("Use a numeric ledger number only for a General Account."))
                company = frappe.db.get_value("Account", row.account, "company")
                key = (company, int(number))
                if key in numbers:
                    frappe.throw(_("Ledger numbers must be unique within a company."))
                numbers.add(key)

        categories = set()
        for row in self.get("voucher_categories", []):
            validate_mapping(row)
            key = (row.category, row.voucher_type, row.voucher_subtype)
            if key in categories:
                frappe.throw(_("Remove duplicate voucher category mappings."))
            categories.add(key)
