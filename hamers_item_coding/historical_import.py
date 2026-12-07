"""Reviewed historical allocations and retryable historical Item imports."""

import hashlib
import json

import frappe
from frappe import _
from frappe.utils import cint

from hamers_item_coding.allocation import DOCTYPE, insert_allocation
from hamers_item_coding.catalog import validate_approved_group
from hamers_item_coding.group_titles import matches_historical_title
from hamers_item_coding.import_staging import save_result
from hamers_item_coding.series import CODE, code_taken, get_locked_current, series_key
from hamers_item_coding.setup import TYPE_FIELD, VALUES_FIELD
from hamers_item_coding.specifications import TYPE_DOCTYPE, active_specifications, prepare_values

BATCH = "HPI Historical Import"
ROW = "HPI Historical Import Row"
FIELDS = ("code", "item_group", "source_reference", "item_name", "stock_uom", "specifications")


def digest(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, ensure_ascii=False).encode()).hexdigest()


def load_batch(name, lock=False):
    frappe.only_for("System Manager")
    frappe.has_permission("Item", "import", throw=True)
    batch = frappe.get_doc(BATCH, name, for_update=lock)
    batch.check_permission("write")
    staged = frappe.get_list(
        ROW, filters={"batch": name}, fields=["name as staging_row", *FIELDS],
        order_by="creation asc, name asc", limit=101,
    )
    if staged and (batch.records or "").strip():
        frappe.throw(_("Use either imported staging rows or legacy JSON for this batch."))
    if lock:
        locked_rows = []
        for record in staged:
            staged_doc = frappe.get_doc(ROW, record.staging_row, for_update=True)
            staged_doc.check_permission("write")
            locked_rows.append({"staging_row": staged_doc.name, **{field: staged_doc.get(field) for field in FIELDS}})
        staged = locked_rows
    records = staged or frappe.parse_json(batch.records or "[]")
    if not isinstance(records, list) or not records or len(records) > 100:
        frappe.throw(_("Provide between 1 and 100 historical records per batch."))
    return batch, records


def parse_row(raw):
    if not isinstance(raw, dict):
        frappe.throw(_("Each historical record must be an object."))
    row = {field: raw.get(field) for field in FIELDS}
    for field in FIELDS[:-1]:
        value = row[field]
        if not isinstance(value, str) or not value.strip() or len(value) > 140:
            frappe.throw(_("Enter a valid {0}.").format(field))
        row[field] = value.strip()
    if not CODE.fullmatch(row["code"]) or row["code"][6:] == "0000":
        frappe.throw(_("Enter a ten-digit code with a nonzero suffix."))
    try:
        row["specifications"] = frappe.parse_json(row["specifications"]) or []
    except (TypeError, ValueError):
        frappe.throw(_("Specifications must contain valid JSON."))
    if not isinstance(row["specifications"], list) or any(
        not isinstance(value, dict) for value in row["specifications"]
    ):
        frappe.throw(_("Specifications must be a list of objects."))
    row["specifications"] = [
        {"attribute_key": entry.get("attribute_key"), "attribute_value": entry.get("attribute_value")}
        for entry in row["specifications"]
    ]
    return row


def inspect_row(row, lock=False):
    code = row["code"]
    prefix = code[:6]
    source_id = digest(row["source_reference"])
    payload_hash = digest(row)
    if not frappe.db.exists(TYPE_DOCTYPE, prefix):
        frappe.throw(_("There is no approved mapping for this prefix."))
    coding_type = frappe.get_doc(TYPE_DOCTYPE, prefix, for_update=lock)
    if not matches_historical_title(coding_type.item_group, row["item_group"]):
        frappe.throw(_("The historical row must name the approved leaf group."))
    current = (get_locked_current(prefix) if lock else
               frappe.db.get_value("Series", series_key(prefix), "current", order_by=None))
    if current is None:
        frappe.throw(_("The counter has not been initialized."))
    source = frappe.db.get_value(
        DOCTYPE, {"source_id": source_id}, ["name", "state", "payload_hash", "item_group"], as_dict=True,
        for_update=lock,
    )
    original_group = row["item_group"]
    if source:
        original_group = source.item_group
        original_payload = {**row, "item_group": original_group}
        if (
            source.name != code
            or not matches_historical_title(coding_type.item_group, original_group)
            or source.payload_hash != digest(original_payload)
        ):
            frappe.throw(_("This source reference already identifies a different historical record."))
        payload_hash = source.payload_hash
    historical = {
        "source_id": source_id, "payload_hash": payload_hash,
        "source_reference": row["source_reference"], "item_group": original_group,
    }
    if source and source.state == "Issued":
        return "Already imported", coding_type.item_group, historical
    if coding_type.disabled or coding_type.ownership_conflict:
        frappe.throw(_("This prefix is disabled or has an ownership conflict."))
    validate_approved_group(coding_type)
    if code_taken(code) or (not source and frappe.db.exists(DOCTYPE, code)):
        frappe.throw(_("This code has already been used or reserved."))
    if not frappe.db.exists("UOM", row["stock_uom"]):
        frappe.throw(_("Select an existing stock unit."))
    prepare_values(row["specifications"], active_specifications(coding_type), allow_missing=True)
    if int(code[6:]) <= max(current, coding_type.historical_floor) and not source:
        return "Needs evidence", coding_type.item_group, historical
    return "Ready", coding_type.item_group, historical


@frappe.whitelist(methods=["POST"])
def approve_reservation(batch, row_number, revision, evidence):
    _, records = load_batch(batch, lock=True)
    if revision != digest(records):
        frappe.throw(_("The batch changed. Preview it again."))
    index = cint(row_number) - 1
    if not 0 <= index < len(records) or not isinstance(evidence, str) or not evidence.strip():
        frappe.throw(_("Select a row and record the verified evidence."))
    row = parse_row(records[index])
    status, _, historical = inspect_row(row, lock=True)
    if status != "Needs evidence":
        frappe.throw(_("Only rows that require evidence can be reserved here."))
    insert_allocation(
        code=row["code"], state="Reserved", evidence=evidence.strip(), **historical,
    )
    return {"status": "Reserved", "code": row["code"]}


@frappe.whitelist(methods=["POST"])
def preview(batch):
    _, records = load_batch(batch)
    return {"revision": digest(records), "rows": process(records)}


@frappe.whitelist(methods=["POST"])
def apply(batch, revision):
    doc, records = load_batch(batch, lock=True)
    if revision != digest(records):
        frappe.throw(_("The batch changed. Preview it again."))
    results = process(records, apply_rows=True)
    for raw, result in zip(records, results, strict=True):
        if isinstance(raw, dict) and (name := raw.get("staging_row")) and not (doc.records or "").strip():
            status = result["status"]
            if status in ("Imported", "Already imported"):
                status = "Applied"
            save_result(ROW, name, status, result.get("message") or result.get("code"))
    frappe.db.set_value(BATCH, doc.name, "results", frappe.as_json(results))
    return {"rows": results}


def process(records, apply_rows=False):
    results = {}
    # Use the same type order across concurrent batches.
    order = range(len(records))
    if apply_rows:
        order = sorted(order, key=lambda index: str(records[index].get("code", ""))
                       if isinstance(records[index], dict) else "")
    for index in order:
        if apply_rows:
            frappe.db.savepoint("hpi_historical_row")
        try:
            row = parse_row(records[index])
            status, current_group, historical = inspect_row(row, lock=apply_rows)
            if apply_rows and status == "Ready":
                insert_item(row, current_group, historical)
                status = "Imported"
            results[index] = {"row": index + 1, "code": row["code"], "status": status}
        except (frappe.ValidationError, frappe.DuplicateEntryError, frappe.UniqueValidationError) as exc:
            if apply_rows:
                frappe.db.rollback(save_point="hpi_historical_row")
            frappe.clear_last_message()
            results[index] = {"row": index + 1, "status": "Rejected", "message": str(exc)}
    return [results[index] for index in range(len(records))]


def insert_item(row, current_group, historical):
    item = frappe.get_doc(
        doctype="Item", item_name=row["item_name"], item_group=current_group,
        stock_uom=row["stock_uom"], **{TYPE_FIELD: row["code"][:6], VALUES_FIELD: row["specifications"]},
    )
    item.flags.hpi_catalog_code = row["code"]
    item.flags.hpi_historical_source = historical
    item.insert()
