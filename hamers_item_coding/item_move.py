"""Preview and atomically move a managed Item with Frappe's native rename."""

import hashlib
import json
import re
from contextvars import ContextVar
from uuid import uuid4

import frappe
from frappe import _
from frappe.model.rename_doc import rename_doc

from hamers_item_coding.allocation import DOCTYPE as ALLOCATION_DOCTYPE, record_issue
from hamers_item_coding.catalog import get_prefix_baseline, matches_baseline, validate_approved_group
from hamers_item_coding.group_titles import matches_historical_title
from hamers_item_coding.item import move_permission, rename_permission, set_technical_signature
from hamers_item_coding.move_dependencies import MOVE_DOCTYPE, inspect_dependencies, verify_live_links
from hamers_item_coding.series import CODE, MAX_SERIAL, allocate_code, get_locked_current, series_key
from hamers_item_coding.setup import TYPE_FIELD, VALUES_FIELD
from hamers_item_coding.specifications import (
    SPEC_FIELDS, TYPE_DOCTYPE, active_specifications, prepare_values, technical_signature,
)

PREVIEW_TTL = 900
REQUEST_ID = re.compile(r"[0-9a-f]{32}")
_audit_document = ContextVar("hpi_item_move_audit", default=None)


def digest(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, default=str).encode()).hexdigest()


def preview_key(request_id):
    return f"hpi:item-move:{request_id}"


def audit_is_authorized(doc):
    return _audit_document.get() is doc


def mapping_state(item, group_name, lock):
    if item.item_group == group_name:
        frappe.throw(_("Choose a different approved Item Group."))
    source_prefix = item.get(TYPE_FIELD)
    if not source_prefix or item.item_code != item.name or item.name[:6] != source_prefix or item.name[6:] == "0000":
        frappe.throw(_("The saved Item must have a valid managed code before it can move."))
    groups = {name: frappe.get_doc("Item Group", name) for name in (item.item_group, group_name)}
    for group in groups.values():
        group.check_permission("read")
    targets = frappe.get_all(TYPE_DOCTYPE, filters={"item_group": group_name}, pluck="name", limit=2)
    if len(targets) != 1 or targets[0] == source_prefix:
        frappe.throw(_("Choose a leaf with a single approved destination coding type."))
    target_prefix = targets[0]
    types = {
        prefix: frappe.get_doc(TYPE_DOCTYPE, prefix, for_update=lock)
        for prefix in sorted((source_prefix, target_prefix))
    }
    if lock:
        groups = {name: frappe.get_doc("Item Group", name, for_update=True) for name in sorted(groups)}
    for prefix, name in ((source_prefix, item.item_group), (target_prefix, group_name)):
        coding_type = types[prefix]
        coding_type.check_permission("read")
        group = groups[name]
        group.check_permission("read")
        family = frappe.get_doc("Item Group", group.parent_item_group) if group.parent_item_group else None
        valid_names = (
            family and family.is_group and family.name.startswith(prefix[:3] + " | ")
            and group.name.startswith(prefix + " | ")
        )
        if (
            coding_type.item_group != name or not valid_names or coding_type.ownership_conflict
            or (coding_type.family_code, coding_type.subfamily_code) != (prefix[:3], prefix[3:])
        ):
            frappe.throw(_("Reconcile the source and destination catalog assignments before moving this Item."))
        family.check_permission("read")
        validate_approved_group(coding_type)
        baseline = get_prefix_baseline(prefix)
        if baseline and (baseline.retired or not matches_baseline(group, baseline)):
            frappe.throw(_("This prefix is retired or its approved catalog assignment needs reconciliation."))

    destination = types[target_prefix]
    if destination.disabled or destination.migration_status != "Complete":
        frappe.throw(_("Enable and complete catalog reconciliation for the destination coding type before moving."))
    return destination, groups[item.item_group], groups[group_name]


def displayed_rows(rows, fields):
    return [{field: row.get(field) for field in fields} for row in rows]


def review_move(item, destination_name, lock=False):
    destination, source_group, target_group = mapping_state(item, destination_name, lock)
    dependencies = inspect_dependencies(item, lock)
    old_issue = frappe.db.get_value(
        ALLOCATION_DOCTYPE, item.name, ["state", "item_group"], as_dict=True, for_update=lock
    )
    if not old_issue or old_issue.state != "Issued" or not matches_historical_title(item.item_group, old_issue.item_group):
        frappe.throw(_("The source Item Code needs a matching issued allocation before it can move."))

    minimum = destination.historical_floor
    baseline = get_prefix_baseline(destination.name)
    if baseline:
        minimum = max(minimum, baseline.historical_floor)
    current = get_locked_current(destination.name) if lock else frappe.db.get_value(
        "Series", series_key(destination.name), "current", order_by=None
    )
    if current is None or current < minimum:
        frappe.throw(_("Reconcile the destination counter before moving this Item."))
    if current >= MAX_SERIAL:
        frappe.throw(_("The destination has no remaining Item Codes."))

    previous = {row.attribute_key: row for row in item.get(VALUES_FIELD) if not row.retired}
    source_type = frappe.get_doc(TYPE_DOCTYPE, item.get(TYPE_FIELD), for_update=lock)
    source_definitions = active_specifications(source_type)
    source_by_meaning = {row["meaning_key"]: previous[row["attribute_key"]]
                         for row in source_definitions if row["meaning_key"] and row["attribute_key"] in previous}
    definitions = displayed_rows(active_specifications(destination), (*SPEC_FIELDS, "meaning_key"))
    for row in definitions:
        old = source_by_meaning.get(row["meaning_key"]) if row["meaning_key"] else None
        value = ""
        if old and (old.value_kind, old.unit or "") == (row["value_kind"], row["unit"] or ""):
            value = old.attribute_value or ""
            if row["value_kind"] == "Choice" and value not in (row["choices"] or "").splitlines():
                value = ""
        row["attribute_value"] = value
        row["change"] = "retained" if value else "review"

    default_fields = (
        "company", "default_warehouse", "default_price_list", "buying_cost_center",
        "default_supplier", "expense_account", "selling_cost_center", "income_account",
    )
    tax_fields = ("item_tax_template", "tax_category", "valid_from", "minimum_net_rate", "maximum_net_rate")
    review = {
        "source": item.name,
        "source_group": source_group.name,
        "destination_group": target_group.name,
        "destination_family": target_group.parent_item_group,
        "prefix": destination.name,
        "specifications": definitions,
        "source_specifications": displayed_rows(previous.values(), (*SPEC_FIELDS, "attribute_value")),
        "source_definition_revision": source_type.modified,
        "removed": sorted(previous.keys() - {row["attribute_key"] for row in definitions}),
        "dependencies": dependencies,
        "defaults": {
            "item": displayed_rows(item.item_defaults, default_fields),
            "source_group": displayed_rows(source_group.item_group_defaults, default_fields),
            "destination_group": displayed_rows(target_group.item_group_defaults, default_fields),
            "item_taxes": displayed_rows(item.taxes, tax_fields),
            "source_taxes": displayed_rows(source_group.taxes, tax_fields),
            "destination_taxes": displayed_rows(target_group.taxes, tax_fields),
        },
    }
    fingerprint = digest([item.creation, item.modified, destination.modified, minimum, review])
    return review, fingerprint, minimum


@frappe.whitelist(methods=["POST"])
def preview(item_code: str, destination_group: str) -> dict:
    frappe.only_for("System Manager")
    if not CODE.fullmatch(item_code) or not destination_group.strip() or len(destination_group) > 140:
        frappe.throw(_("Select a saved Item and a destination Item Group."))
    item = frappe.get_doc("Item", item_code)
    item.check_permission("write")
    review, fingerprint, _ = review_move(item, destination_group)
    request_id = uuid4().hex
    frappe.cache.set_value(
        preview_key(request_id),
        {"user": frappe.session.user, "item": item.name, "group": destination_group, "fingerprint": fingerprint},
        expires_in_sec=PREVIEW_TTL,
    )
    return {"request_id": request_id, **review}


def replay(request_id, intent, lock=False):
    fields = ["name", "item", "actor", "intent_hash", "new_code"]
    audit = frappe.db.get_value(MOVE_DOCTYPE, request_id, fields, as_dict=True, for_update=lock)
    if not audit:
        return None
    if audit.actor != frappe.session.user or audit.intent_hash != intent:
        frappe.throw(_("This confirmation has already been used. Create a new preview."))
    frappe.get_doc("Item", audit.item, for_update=lock).check_permission("write")
    return {"item": audit.item, "item_code": audit.new_code, "audit": audit.name, "replayed": True}


@frappe.whitelist(methods=["POST"])
def confirm(request_id: str, values: str | dict[str, str], reason: str, dependencies_reviewed: bool = False) -> dict:
    frappe.only_for("System Manager")
    if isinstance(values, str):
        try:
            values = json.loads(values)
        except ValueError:
            frappe.throw(_("Enter valid destination specifications."))
    if not isinstance(values, dict) or any(
        not isinstance(key, str) or not isinstance(value, str) for key, value in values.items()
    ):
        frappe.throw(_("Enter valid destination specifications."))
    reason = reason.strip()
    if not REQUEST_ID.fullmatch(request_id) or not reason or len(reason) > 1000 or not dependencies_reviewed:
        frappe.throw(_("Give a reason and confirm that external references have been reviewed."))
    intent = digest([values, reason, dependencies_reviewed])
    if result := replay(request_id, intent):
        return result
    state = frappe.cache.get_value(preview_key(request_id))
    if not state or state["user"] != frappe.session.user:
        frappe.throw(_("This preview expired or belongs to a different user. Preview the move again."))

    old_code = state["item"]
    # Match the allocator's type-first order so two requests for one prefix
    # cannot wait on each other's Item rows while native rename scans Links.
    source_type = frappe.db.get_value("Item", old_code, TYPE_FIELD)
    destination_type = frappe.db.get_value(TYPE_DOCTYPE, {"item_group": state["group"]}, "name")
    for prefix in sorted({source_type, destination_type} - {None, ""}):
        frappe.get_doc(TYPE_DOCTYPE, prefix, for_update=True)
    if not frappe.db.get_value("Item", old_code, "name", for_update=True):
        if result := replay(request_id, intent, lock=True):
            return result
        frappe.throw(_("The source Item changed. Open the current Item and preview the move again."))
    item = frappe.get_doc("Item", old_code, for_update=True)
    item.check_permission("write")
    review, fingerprint, minimum = review_move(item, state["group"], lock=True)
    if fingerprint != state["fingerprint"]:
        frappe.throw(_("The Item, catalog, defaults, or dependencies changed. Preview the move again."))

    prefix = review["prefix"]
    definitions = review["specifications"]
    if set(values) != {row["attribute_key"] for row in definitions}:
        frappe.throw(_("Review and submit every destination specification."))
    prepared = prepare_values(
        [{"attribute_key": key, "attribute_value": value} for key, value in values.items()],
        definitions,
    )
    proposed = frappe.get_doc(item.as_dict())
    proposed.item_group = review["destination_group"]
    proposed.set(TYPE_FIELD, prefix)
    proposed.check_permission("write")
    set_technical_signature(proposed, technical_signature(proposed, prefix, prepared))
    return apply_move(item, review, request_id, intent, reason, prepared, minimum)


def apply_move(item, review, request_id, intent, reason, prepared, minimum):
    old_code, old_group, old_type = item.name, item.item_group, item.get(TYPE_FIELD)
    group, prefix = review["destination_group"], review["prefix"]
    original_specs = displayed_rows(item.get(VALUES_FIELD), (*SPEC_FIELDS, "attribute_value"))
    code = allocate_code(prefix, minimum_current=minimum)
    token = rename_permission.set((item, old_code, code, False))
    try:
        rename_doc(doc=item, new=code, merge=False, show_alert=False, rebuild_search=False)
    finally:
        rename_permission.reset(token)
    verify_live_links(old_code)

    moved = frappe.get_doc("Item", code, for_update=True)
    moved.item_name = item.item_name
    moved.item_group = group
    moved.set(TYPE_FIELD, prefix)
    moved.set(VALUES_FIELD, prepared)
    token = move_permission.set((moved, old_group, old_type, group, prefix, code))
    try:
        moved.save()
    finally:
        move_permission.reset(token)

    record_issue(code, moved.item_group)
    audit = frappe.get_doc(
        doctype=MOVE_DOCTYPE, request_id=request_id, item=code, old_code=old_code, new_code=code,
        source_group=old_group, destination_group=group, actor=frappe.session.user, reason=reason,
        intent_hash=intent, source_specifications=frappe.as_json(original_specs),
        destination_specifications=frappe.as_json(prepared),
    )
    token = _audit_document.set(audit)
    try:
        audit.insert()
    finally:
        _audit_document.reset(token)
    frappe.enqueue(
        "frappe.utils.global_search.rebuild_for_doctype", doctype="Item", enqueue_after_commit=True
    )
    return {"item": code, "item_code": code, "audit": audit.name, "replayed": False}
