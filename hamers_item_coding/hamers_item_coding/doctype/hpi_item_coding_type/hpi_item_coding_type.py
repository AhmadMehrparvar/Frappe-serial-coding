import frappe
from frappe import _
from frappe.model.document import Document

from hamers_item_coding.catalog import (
    find_conflicting_item,
    get_leaf,
    get_prefix_baseline,
    matches_baseline,
    validate_approved_group,
)
from hamers_item_coding.series import (
    MAX_SERIAL,
    highest_existing_serial,
    initialize_series,
    lock_series,
    reconcile_series,
)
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
        if not 0 <= self.historical_floor <= MAX_SERIAL:
            frappe.throw(_("The approved historical serial floor must be between 0 and 9999."))
        if previous:
            self.validate_existing_ownership(previous)
        else:
            self.assign_ownership()
        validate_definitions(self)
        self.validate_definition_changes()
        self.validate_migration_status()

    def assign_ownership(self):
        group = get_leaf(self.item_group, for_update=True)
        baseline = get_prefix_baseline(self.name)
        if baseline and baseline.retired:
            frappe.throw(_("Prefix {0} is retired and cannot be assigned.").format(self.name))
        if baseline and not matches_baseline(group, baseline):
            frappe.throw(_("Prefix {0} is reserved for {1} under {2}.").format(
                self.name, baseline.expected_leaf, baseline.expected_parent
            ))
        self.approved_parent_group = group.parent_item_group
        if baseline:
            self.historical_floor = max(self.historical_floor, baseline.historical_floor)
        previous_counter = lock_series(self.name)
        self.requires_reconciliation = bool(
            baseline or self.historical_floor or previous_counter or highest_existing_serial(self.name)
        )
        self.ownership_evidence = None
        self.ownership_conflict = None
        if conflicting_item := find_conflicting_item(self.name, self.item_group):
            self.ownership_conflict = _("Historical Item {0} belongs to a different coding assignment.").format(
                conflicting_item
            )
        elif previous_counter:
            self.ownership_conflict = _("This prefix has a counter from a previous assignment. Verify its ownership.")

    def validate_existing_ownership(self, previous):
        if self.item_group != previous.item_group:
            frappe.throw(_("An approved leaf cannot be relinked without a formal migration."))
        self.approved_parent_group = previous.approved_parent_group
        self.requires_reconciliation = previous.requires_reconciliation
        self.ownership_conflict = previous.ownership_conflict
        if self.historical_floor < previous.historical_floor:
            frappe.throw(_("The approved historical serial floor cannot be lowered."))
        validate_approved_group(self)

        if not self.ownership_conflict:
            self.ownership_evidence = previous.ownership_evidence
            return
        if not (self.ownership_evidence or "").strip():
            return

        frappe.only_for("System Manager")
        baseline = get_prefix_baseline(self.name)
        if baseline and baseline.retired:
            frappe.throw(_("Prefix {0} is retired.").format(self.name))
        if conflicting_item := find_conflicting_item(self.name, self.item_group):
            frappe.throw(_("Historical Item {0} conflicts with the approved leaf.").format(conflicting_item))
        self.ownership_conflict = None
        self.migration_status = "Complete"

    def validate_migration_status(self):
        previous = self.get_doc_before_save()
        old_status = previous.migration_status if previous else "Pending"
        if old_status == "Complete" and self.migration_status != "Complete":
            frappe.throw(_("A completed catalog migration cannot be reopened."))
        if old_status == "Open" and self.migration_status == "Pending":
            frappe.throw(_("Complete the open catalog migration before issuing new codes."))
        if self.migration_status == "Complete":
            if not previous:
                frappe.throw(_("Save the coding type before completing its catalog migration."))
            if self.ownership_conflict:
                if old_status != "Complete":
                    frappe.throw(_("Resolve the prefix ownership conflict before completing reconciliation."))
                return
            if previous.ownership_conflict and lock_series(self.name) is None:
                initialize_series(self.name)
            if previous.ownership_conflict or old_status != "Complete" or self.historical_floor > previous.historical_floor:
                reconcile_series(self.name, self.historical_floor)

    def validate_definition_changes(self):
        previous = self.get_doc_before_save()
        if not self.flags.hpi_specification_migration:
            retired = {row.attribute_key for row in self.specifications if row.retired}
            before = {row.attribute_key for row in previous.specifications if row.retired} if previous else set()
            if retired != before:
                frappe.throw(_("Retire specifications through the specification import workflow."))
        if previous and frappe.flags.in_import:
            existing_keys = {row.attribute_key for row in previous.specifications}
            if existing_keys - {row.attribute_key for row in self.specifications}:
                frappe.throw(_("Use specification staging for sparse changes to existing definitions."))
        if self.flags.hpi_specification_migration or not previous or not frappe.db.exists("Item", {TYPE_FIELD: self.name}):
            return
        current = {row["attribute_key"]: row for row in get_specifications(self)}
        prior_keys = {row.attribute_key for row in previous.specifications}
        if any((row["native_attribute"] or row["meaning_key"]) and key not in prior_keys for key, row in current.items()):
            frappe.throw(_("Use specification synchronization to add a mapping or meaning key."))
        for old in get_specifications(previous):
            key = old["attribute_key"]
            new = current.get(key)
            if (
                not new
                or new["native_attribute"] != old["native_attribute"]
                or new["meaning_key"] != old["meaning_key"]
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
