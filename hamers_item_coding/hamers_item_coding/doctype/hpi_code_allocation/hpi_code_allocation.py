import frappe
from frappe import _
from frappe.model.document import Document


class HPICodeAllocation(Document):
    def validate(self):
        if not (self.is_new() and self.flags.hpi_internal_allocation):
            frappe.throw(_("Use the Item or historical import workflow to allocate codes."))

    def on_trash(self):
        frappe.throw(_("Code allocation history cannot be deleted."))

    def before_rename(self, old, new, merge=False):
        frappe.throw(_("Code allocations cannot be renamed or merged."))
