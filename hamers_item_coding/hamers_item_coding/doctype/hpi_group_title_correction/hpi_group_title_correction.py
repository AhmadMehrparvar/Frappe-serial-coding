import frappe
from frappe import _
from frappe.model.document import Document

from hamers_item_coding.group_titles import audit_is_authorized


class HPIGroupTitleCorrection(Document):
    def validate(self):
        if not (self.is_new() and audit_is_authorized(self)):
            frappe.throw(_("Use the Item Group title correction action to record a correction."))

    def on_trash(self):
        frappe.throw(_("Item Group title corrections cannot be deleted."))

    def before_rename(self, old, new, merge=False):
        frappe.throw(_("Item Group title corrections cannot be renamed or merged."))
