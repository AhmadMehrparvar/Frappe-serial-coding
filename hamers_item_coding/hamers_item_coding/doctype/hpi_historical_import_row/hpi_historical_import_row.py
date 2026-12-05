import frappe
from frappe import _

from hamers_item_coding.historical_import import BATCH
from hamers_item_coding.import_staging import StagedImportRow


class HPIHistoricalImportRow(StagedImportRow):
    def before_validate(self):
        batch = frappe.get_doc(BATCH, self.batch, for_update=True)
        batch.check_permission("write")
        if (batch.records or "").strip():
            frappe.throw(_("This batch uses legacy JSON records. Create a batch for imported rows."))
        previous = self.get_doc_before_save()
        if previous and previous.batch != self.batch:
            frappe.throw(_("An import row cannot be moved to another batch."))
