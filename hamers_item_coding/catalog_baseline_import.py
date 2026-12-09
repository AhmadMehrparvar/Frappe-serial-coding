"""Review and apply a single approved catalog baseline row."""

import hashlib
import json
import re

import frappe
from frappe import _

from hamers_item_coding.catalog import PREFIX_DOCTYPE, find_conflicting_item, get_leaf
from hamers_item_coding.import_staging import save_result
from hamers_item_coding.patches.v1_2.store_catalog_configuration import insert_baseline
from hamers_item_coding.series import MAX_SERIAL, lock_series
from hamers_item_coding.specifications import TYPE_DOCTYPE

STAGING = "HPI Catalog Baseline Import"
FIELDS = ("expected_parent", "expected_leaf", "historical_floor", "retired")


def load_row(name: str, lock: bool = False):
    frappe.only_for("System Manager")
    frappe.has_permission(STAGING, "import", throw=True)
    row = frappe.get_doc(STAGING, name, for_update=lock)
    row.check_permission("write")
    return row


def inspect(row, lock: bool = False) -> dict:
    prefix = row.prefix or ""
    if not re.fullmatch(r"[0-9]{6}", prefix):
        frappe.throw(_("Prefix must contain exactly six ASCII digits, including leading zeros."))
    if not (row.evidence or "").strip():
        frappe.throw(_("Provide approval evidence."))
    if not 0 <= row.historical_floor <= MAX_SERIAL:
        frappe.throw(_("Historical floor must be between 0 and 9999."))
    proposal = {field: row.get(field) or (0 if field in ("historical_floor", "retired") else "") for field in FIELDS}
    has_owner = bool(proposal["expected_parent"] and proposal["expected_leaf"])
    if bool(proposal["expected_parent"]) != bool(proposal["expected_leaf"]) or (not has_owner and not proposal["retired"]):
        frappe.throw(_("Enter both the approved parent and leaf for an active prefix."))
    coding = frappe.get_doc(TYPE_DOCTYPE, prefix, for_update=lock) if frappe.db.exists(TYPE_DOCTYPE, prefix) else None
    group = get_leaf(proposal["expected_leaf"], for_update=lock) if has_owner else None
    if group and group.parent_item_group != proposal["expected_parent"]:
        frappe.throw(_("The leaf is not under the proposed parent."))
    if group and not coding and frappe.db.exists(TYPE_DOCTYPE, prefix):
        coding = frappe.get_doc(TYPE_DOCTYPE, prefix, for_update=lock)
    if coding and (not group or coding.item_group != group.name or coding.approved_parent_group != group.parent_item_group):
        frappe.throw(_("The prefix is already assigned to a different parent or leaf."))
    if group and frappe.db.get_value(TYPE_DOCTYPE, {"item_group": group.name, "name": ["!=", prefix]}, "name", for_update=lock):
        frappe.throw(_("This leaf is already assigned to another coding type."))
    if find_conflicting_item(prefix, group.name if group else ""):
        frappe.throw(_("Existing Item ownership conflicts with this prefix."))
    allocations = frappe.get_all("HPI Code Allocation", filters={"code": ["like", prefix + "%"]},
                                 fields=["code", "item_group", "state"], order_by="code")
    if any(not group or entry.item_group != group.name for entry in allocations):
        frappe.throw(_("Existing allocation ownership conflicts with this prefix."))
    if group and frappe.db.get_value(PREFIX_DOCTYPE, {"expected_leaf": group.name, "name": ["!=", prefix]}, "name", for_update=lock):
        frappe.throw(_("This leaf already belongs to another baseline prefix."))
    current = frappe.db.get_value(PREFIX_DOCTYPE, prefix, list(FIELDS), as_dict=True, for_update=lock)
    if current:
        if (current.expected_parent or "", current.expected_leaf or "") != (proposal["expected_parent"], proposal["expected_leaf"]):
            frappe.throw(_("Existing baseline ownership cannot be reassigned through import."))
        if current.retired and not proposal["retired"]:
            frappe.throw(_("A retired prefix cannot be reactivated through import."))
        if proposal["historical_floor"] < current.historical_floor:
            frappe.throw(_("The protected historical floor cannot be lowered."))
    if coding and proposal["historical_floor"] < coding.historical_floor:
        frappe.throw(_("The proposed floor is below the coding type's protected floor."))
    counter = lock_series(prefix) if lock else frappe.db.get_value("Series", "HPI-ITEM-" + prefix, "current", order_by=None)
    state = [row.name, row.modified, prefix, proposal, current, coding.modified if coding else None, counter, allocations]
    revision = hashlib.sha256(json.dumps(state, sort_keys=True, default=str).encode()).hexdigest()
    return {"prefix": prefix, "before": current, "proposed": proposal, "counter": counter, "revision": revision}


@frappe.whitelist(methods=["POST"])
def preview(name: str) -> dict:
    row = load_row(name)
    if row.status == "Applied":
        return {"status": row.status, "result": row.result}
    try:
        return {"status": "Ready", **inspect(row)}
    except frappe.ValidationError as exc:
        frappe.clear_last_message()
        return {"status": "Rejected", "result": str(exc)}


@frappe.whitelist(methods=["POST"])
def apply(name: str, revision: str) -> dict:
    row = load_row(name, lock=True)
    if row.status == "Applied":
        return {"status": row.status, "result": row.result}
    if not revision:
        frappe.throw(_("Preview the row before applying it."))
    report = inspect(row, lock=True)
    if report["revision"] != revision:
        frappe.throw(_("The row or catalog changed. Preview again."))
    values = report["proposed"]
    if report["before"]:
        frappe.db.set_value(PREFIX_DOCTYPE, row.prefix, values)
    else:
        insert_baseline(row.prefix, **values)
    if frappe.db.exists(TYPE_DOCTYPE, row.prefix):
        coding = frappe.get_doc(TYPE_DOCTYPE, row.prefix, for_update=True)
        coding.historical_floor = max(coding.historical_floor, row.historical_floor)
        if row.retired:
            coding.disabled = 1
        coding.save()
    result = _("Approved baseline applied; ownership and allocation history were preserved.")
    save_result(STAGING, row.name, "Applied", result)
    frappe.db.set_value(STAGING, row.name, "audit_snapshot", frappe.as_json({
        "actor": frappe.session.user, "evidence": row.evidence, "before": report["before"],
        "after": values, "counter_before": report["counter"],
    }))
    return {"status": "Applied", "result": result}
