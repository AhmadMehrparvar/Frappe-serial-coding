import frappe

from hamers_item_coding.approved_prefixes import APPROVED_GROUPS, FAMILY_TITLES, RETIRED_PREFIXES
from hamers_item_coding.catalog import PREFIX_DOCTYPE, find_conflicting_item, matches_baseline
from hamers_item_coding.series import initialize_series, lock_series
from hamers_item_coding.specifications import TYPE_DOCTYPE


def seed_prefix_baseline():
    """Install the revision-155 baseline without replacing any site records."""
    for prefix, (title, floor) in APPROVED_GROUPS.items():
        insert_baseline(
            prefix,
            expected_leaf=f"{prefix} | {title}",
            expected_parent=f"{prefix[:3]} | {FAMILY_TITLES[prefix[:3]]}",
            historical_floor=floor,
        )
    for prefix in sorted(RETIRED_PREFIXES):
        insert_baseline(prefix, retired=1)


def insert_baseline(prefix, **fields):
    if not frappe.db.exists(PREFIX_DOCTYPE, prefix):
        frappe.get_doc(doctype=PREFIX_DOCTYPE, prefix=prefix, **fields).insert(ignore_permissions=True)


def execute():
    seed_prefix_baseline()
    conflicts = []
    for coding_type in frappe.get_all(
        TYPE_DOCTYPE,
        filters={"approved_parent_group": ["is", "not set"]},
        fields=["name", "item_group", "migration_status", "historical_floor"],
        order_by="name",
    ):
        prefix = coding_type.name
        baseline = frappe.get_doc(PREFIX_DOCTYPE, prefix) if frappe.db.exists(PREFIX_DOCTYPE, prefix) else None
        group = frappe.db.get_value(
            "Item Group", coding_type.item_group, ["name", "parent_item_group", "is_group"], as_dict=True
        )
        floor = max(coding_type.historical_floor, baseline.historical_floor if baseline else 0)
        current = lock_series(prefix)
        conflict = None
        if not baseline or baseline.retired or not matches_baseline(group, baseline):
            conflict = "The existing leaf and parent do not match an active revision-155 assignment."
        elif conflicting_item := find_conflicting_item(prefix, coding_type.item_group):
            conflict = f"Historical Item {conflicting_item} belongs to a different coding assignment."
        elif coding_type.migration_status == "Complete" and (current is None or current < floor):
            conflict = "The stored counter is missing or below the approved historical floor."

        if current is None and not conflict:
            initialize_series(prefix)
        frappe.db.set_value(TYPE_DOCTYPE, prefix, {
            "approved_parent_group": group.parent_item_group if group else None,
            "historical_floor": floor,
            "requires_reconciliation": 1,
            "ownership_conflict": conflict,
        }, update_modified=False)
        if conflict:
            conflicts.append(prefix)

    if conflicts:
        print("Review prefix ownership conflicts in HPI Item Coding Type: " + ", ".join(conflicts))
