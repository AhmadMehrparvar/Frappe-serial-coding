import frappe
from frappe import _
from frappe.model.document import Document


class StagedImportRow(Document):
    def validate(self):
        previous = self.get_doc_before_save()
        if previous and previous.status == "Applied":
            frappe.throw(_("An applied import row cannot be edited."))
        self.status = "Pending"
        self.result = None

    def on_trash(self):
        frappe.throw(_("Keep import rows for audit and retry."))


def save_result(doctype, name, status, result):
    frappe.db.set_value(doctype, name, {"status": status, "result": result})
