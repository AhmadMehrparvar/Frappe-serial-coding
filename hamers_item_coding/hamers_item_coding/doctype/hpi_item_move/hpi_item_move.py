import frappe
from frappe import _
from frappe.model.document import Document

from hamers_item_coding.item_move import audit_is_authorized


class HPIItemMove(Document):
    def validate(self):
        if not (self.is_new() and audit_is_authorized(self)):
            frappe.throw(_("Use the Item move action to record a move."))

    def on_trash(self):
        frappe.throw(_("Item move history cannot be deleted."))

    def before_rename(self, old, new, merge=False):
        frappe.throw(_("Item move history cannot be renamed or merged."))
