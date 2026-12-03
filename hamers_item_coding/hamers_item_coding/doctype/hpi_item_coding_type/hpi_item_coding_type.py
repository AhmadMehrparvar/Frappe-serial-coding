import frappe
from frappe import _
from frappe.model.document import Document

from hamers_item_coding.approved_prefixes import HISTORICAL_SERIALS
from hamers_item_coding.catalog import has_coding_history, validate_group
from hamers_item_coding.series import initialize_series, reconcile_series
from hamers_item_coding.setup import TYPE_FIELD
from hamers_item_coding.specifications import (
    get_prefix,
    get_specifications,
    validate_definitions,
)


class HPIItemCodingType(Document):
    def autoname(self):
        self.name = get_prefix(self.family_code, self.subfamily_code)

    def validate(self):
        if self.name != get_prefix(self.family_code, self.subfamily_code):
            frappe.throw(_("A coding type's family and subfamily codes cannot be changed."))
        previous = self.get_doc_before_save()
        if previous and previous.item_group != self.item_group and has_coding_history(previous):
            frappe.throw(_("An Item Group linked to an issued or reconciled prefix requires a formal migration."))
        validate_group(self.item_group, self.name)
        validate_definitions(self)
        self.validate_definition_changes()
        self.validate_migration_status()

    def validate_migration_status(self):
        previous = self.get_doc_before_save()
        old_status = previous.migration_status if previous else "Pending"
        if old_status == "Complete" and self.migration_status != "Complete":
            frappe.throw(_("A completed catalog migration cannot be reopened."))
        if old_status == "Open" and self.migration_status == "Pending":
            frappe.throw(_("Complete the open catalog migration before issuing new codes."))
        if self.migration_status == "Complete" and old_status != "Complete":
            if not previous:
                frappe.throw(_("Save the coding type before completing its catalog migration."))
            reconcile_series(self.name, HISTORICAL_SERIALS[self.name])

    def validate_definition_changes(self):
        previous = self.get_doc_before_save()
        if not previous or not frappe.db.exists("Item", {TYPE_FIELD: self.name}):
            return
        current = {row["attribute_key"]: row for row in get_specifications(self)}
        for old in get_specifications(previous):
            key = old["attribute_key"]
            new = current.get(key)
            if (
                not new
                or new["value_kind"] != old["value_kind"]
                or new["unit"] != old["unit"]
                or not set(old["choices"].splitlines()).issubset(new["choices"].splitlines())
            ):
                frappe.throw(
                    _("You cannot remove or redefine a specification after Items use this type: {0}.").format(
                        key
                    )
                )

    def after_insert(self):
        initialize_series(self.name)

    def before_rename(self, old_name, new_name, merge=False):
        frappe.throw(_("A coding type's prefix cannot be renamed or merged."))

    def on_trash(self):
        frappe.throw(_("Disable the coding type to retire this prefix."))
