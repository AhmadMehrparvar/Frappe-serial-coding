import frappe
from frappe import _
from frappe.model.document import Document


class EivaCFOReportingSettings(Document):
    def validate(self):
        seen = set()
        for row in self.account_levels:
            if row.account in seen:
                frappe.throw(_("Map each account only once. Duplicate account: {0}").format(row.account))
            seen.add(row.account)
