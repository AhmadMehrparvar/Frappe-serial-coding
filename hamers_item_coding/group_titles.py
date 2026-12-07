"""Correct native Item Group titles while keeping catalog identity."""

import re
from contextvars import ContextVar

import frappe
from frappe import _
from frappe.model.naming import validate_name
from frappe.model.rename_doc import rename_doc

from hamers_item_coding.catalog import PREFIX_DOCTYPE
from hamers_item_coding.specifications import TYPE_DOCTYPE

AUDIT_DOCTYPE = "HPI Group Title Correction"
TITLE_PATTERN = re.compile(r"([0-9]{3}(?:[0-9]{3})?) \| (.+)")
_correction = ContextVar("hpi_group_title_correction", default=None)


def rename_is_authorized(doc, old_name, new_name, merge):
    correction = _correction.get()
    return (
        correction is not None
        and not merge
        and correction[0] is doc
        and correction[1:] == (old_name, new_name)
    )


def audit_is_authorized(audit):
    correction = _correction.get()
    return correction is not None and correction[1:] == (audit.old_name, audit.item_group)


def matches_historical_title(current, historical):
    return current == historical or bool(frappe.db.exists(
        AUDIT_DOCTYPE, {"item_group": current, "old_name": historical}
    ))


def get_affected_rows(doctype, group, leaf_field, family_field):
    names = frappe.get_all(
        doctype, or_filters={leaf_field: group, family_field: group}, pluck="name", order_by="name"
    )
    return [frappe.get_doc(doctype, name, for_update=True) for name in names]


def validate_catalog_identity(group, digits, types, baselines):
    if not (types or baselines) or not group.parent_item_group or bool(group.is_group) != (len(digits) == 3):
        frappe.throw(_("Select an approved family or subcategory."))
    for rows, leaf, parent in (
        (types, "item_group", "approved_parent_group"),
        (baselines, "expected_leaf", "expected_parent"),
    ):
        for row in rows:
            expected_digits = row.name[:3] if group.is_group else row.name
            expected_field = parent if group.is_group else leaf
            if row.get("retired") or digits != expected_digits or row.get(expected_field) != group.name:
                frappe.throw(_("The Item Group does not match the approved catalog identity."))
    for coding_type in types:
        leaf = frappe.get_doc("Item Group", coding_type.item_group)
        if leaf.is_group or leaf.parent_item_group != coding_type.approved_parent_group:
            frappe.throw(_("Reconcile the approved group before correcting its title."))
        baseline = frappe.get_doc(PREFIX_DOCTYPE, coding_type.name) if frappe.db.exists(
            PREFIX_DOCTYPE, coding_type.name
        ) else None
        if baseline and (
            baseline.retired or baseline.expected_leaf != leaf.name
            or baseline.expected_parent != leaf.parent_item_group
        ):
            frappe.throw(_("Reconcile the stored catalog baseline before correcting this title."))


@frappe.whitelist(methods=["POST"])
def correct_title(item_group: str, title: str, reason: str) -> dict[str, str]:
    frappe.only_for("System Manager")
    if not isinstance(item_group, str) or not item_group.strip() or len(item_group) > 140:
        frappe.throw(_("Select an Item Group."))
    if not isinstance(title, str) or not isinstance(reason, str):
        frappe.throw(_("Enter a title and reason."))
    title, reason = title.strip(), reason.strip()
    if not title or "|" in title or any(ord(char) < 32 or ord(char) == 127 for char in title):
        frappe.throw(_("Enter only the new title. The numeric code is kept automatically."))
    if not reason or len(reason) > 1000:
        frappe.throw(_("Enter a reason with up to 1000 characters."))

    group = frappe.get_doc("Item Group", item_group)
    group.check_permission("write")
    match = TITLE_PATTERN.fullmatch(group.name)
    if not match:
        frappe.throw(_("The Item Group name must include its numeric catalog code."))
    digits = match[1]
    new_name = validate_name("Item Group", f"{digits} | {title}")
    if len(new_name) > 140 or new_name == group.name:
        frappe.throw(_("Enter a different title that fits within the 140-character Item Group name."))

    types = get_affected_rows(TYPE_DOCTYPE, item_group, "item_group", "approved_parent_group")
    baselines = get_affected_rows(PREFIX_DOCTYPE, item_group, "expected_leaf", "expected_parent")
    group = frappe.get_doc("Item Group", item_group, for_update=True)
    group.check_permission("write")
    validate_catalog_identity(group, digits, types, baselines)
    target = frappe.db.get_value("Item Group", {"item_group_name": new_name}, "name")
    if target and target != group.name:
        frappe.throw(_("An Item Group already has that name or title."))

    token = _correction.set((group, group.name, new_name))
    try:
        # Keep the native hooks and permission checks. Defer search until commit.
        rename_doc(doc=group, new=new_name, merge=False, show_alert=False, rebuild_search=False)
        field = "expected_parent" if group.is_group else "expected_leaf"
        for baseline in baselines:
            baseline.db_set(field, new_name)
        if not group.is_group:
            for coding_type in types:
                if coding_type.type_title == match[2]:
                    coding_type.db_set("type_title", title)
        audit = frappe.get_doc(
            doctype=AUDIT_DOCTYPE, item_group=new_name, old_name=item_group,
            new_name=new_name, reason=reason, actor=frappe.session.user,
        ).insert()
    finally:
        _correction.reset(token)

    def clear_group_cache():
        for name in (item_group, new_name):
            frappe.cache.hdel("child_item_groups", name)

    frappe.db.after_commit.add(clear_group_cache)
    frappe.enqueue(
        "frappe.utils.global_search.rebuild_for_doctype", doctype="Item Group", enqueue_after_commit=True
    )
    return {"item_group": new_name, "audit": audit.name}
