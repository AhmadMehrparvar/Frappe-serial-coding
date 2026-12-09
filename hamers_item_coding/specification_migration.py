"""Preview and explicitly synchronize an approved specification template."""

import hashlib
from decimal import Decimal, localcontext

import frappe
from frappe import _
from frappe.utils import now

from hamers_item_coding.setup import SIGNATURE_FIELD, TYPE_FIELD, VALUES_FIELD
from hamers_item_coding.specifications import (
    DEFINITION_FIELDS, NUMBER_PATTERNS, TYPE_DOCTYPE, get_specifications,
    prepare_values, technical_signature, validate_definitions, variant_mapping_problems,
)

BATCH_SIZE = 100


@frappe.whitelist(methods=["POST"])
def preview(coding_type, definitions, factors=None):
    return migrate(coding_type, definitions, factors)


@frappe.whitelist(methods=["POST"])
def apply(coding_type, definitions, revision, factors=None):
    if not revision:
        frappe.throw(_("Preview the specification changes before applying them."))
    return migrate(coding_type, definitions, factors, revision)


def migrate(coding_type, definitions, factors, revision=None, *, allow_retirement=False):
    frappe.only_for("System Manager")
    template = frappe.get_doc(TYPE_DOCTYPE, coding_type, for_update=bool(revision))
    template.check_permission("write")
    original = {row.attribute_key: row.as_dict() for row in template.specifications}
    definitions = frappe.parse_json(definitions)
    if not isinstance(definitions, list) or any(not isinstance(row, dict) for row in definitions):
        frappe.throw(_("Provide a list of specification definitions."))
    if not allow_retirement:
        for row in definitions:
            row["retired"] = original.get(str(row.get("attribute_key")), {}).get("retired", 0)
    template.set("specifications", [
        {**original.get(str(row.get("attribute_key")), {}),
         **{key: row[key] for key in DEFINITION_FIELDS if key in row}, "idx": idx}
        for idx, row in enumerate(definitions, 1)
    ])
    validate_definitions(template)
    definitions = get_specifications(template)
    if original.keys() - {row["attribute_key"] for row in definitions}:
        frappe.throw(_("Existing specification keys must be retained."))

    factors = frappe.parse_json(factors) if factors else {}
    if not isinstance(factors, dict) or set(factors) - {row["attribute_key"] for row in definitions}:
        frappe.throw(_("Enter conversion factors by specification key."))
    factors = {key: str(value) for key, value in factors.items()}
    for value in factors.values():
        if len(value) > 140 or not NUMBER_PATTERNS["Decimal"].fullmatch(value) or Decimal(value) <= 0:
            frappe.throw(_("Conversion factors must be positive decimals."))

    digest = hashlib.sha256()
    digest.update(frappe.as_json([template.name, template.modified, definitions, factors]).encode())
    report = {"items": 0, "changes": [], "incomplete": [], "errors": []}
    report["meaning_changes"] = [
        {"key": row["attribute_key"], "before": original.get(row["attribute_key"], {}).get("meaning_key") or "",
         "after": row["meaning_key"]}
        for row in definitions
        if (original.get(row["attribute_key"], {}).get("meaning_key") or "") != row["meaning_key"]
    ]
    signatures = {}
    updates = []
    cursor = ""
    while names := frappe.get_all(
        "Item", filters={TYPE_FIELD: template.name, "name": [">", cursor]},
        order_by="name", pluck="name", limit=BATCH_SIZE,
    ):
        for name in names:
            item = frappe.get_doc("Item", name, for_update=bool(revision))
            item.check_permission("read")
            item.check_permission("write")
            if item.get(TYPE_FIELD) != template.name:
                frappe.throw(_("The affected items changed. Preview again."))
            digest.update(frappe.as_json([name, item.modified]).encode())
            report["items"] += 1
            problems = variant_mapping_problems(item, definitions)
            if problems:
                report["errors"].append({"item": name, "mapping_conflicts": problems})
                continue
            try:
                rows = plan_rows(item, definitions, factors)
            except frappe.ValidationError as exc:
                frappe.clear_last_message()
                report["errors"].append({"item": name, "message": str(exc)})
                continue
            planned = frappe.get_doc(item.as_dict())
            planned.set(VALUES_FIELD, rows)
            problems = variant_mapping_problems(planned, definitions)
            if problems:
                report["errors"].append({"item": name, "mapping_conflicts": problems})
                continue
            signature = technical_signature(item, template.name, rows)
            if signature and signature in signatures:
                report["errors"].append({"item": name, "duplicate_of": signatures[signature]})
            if signature:
                signatures[signature] = name
            missing = [row["attribute_key"] for row in rows if row["required_value"] and not row["attribute_value"]]
            if missing:
                report["incomplete"].append({"item": name, "keys": missing})
            existing = {row.attribute_key: row for row in item.get(VALUES_FIELD)}
            changes = [
                {"key": row["attribute_key"], "before": old.attribute_value if old else None,
                 "after": row["attribute_value"], "from_unit": old.unit if old else None, "to_unit": row["unit"]}
                for row in rows
                if not (old := existing.get(row["attribute_key"]))
                or any((old.get(key) or "") != (value or "") for key, value in row.items())
            ]
            if changes or [row["attribute_key"] for row in rows] != list(existing) or signature != item.get(SIGNATURE_FIELD):
                report["changes"].append({"item": name, "specifications": changes})
                if revision:
                    updates.append((item, rows, signature))
        cursor = names[-1]

    report["revision"] = digest.hexdigest()
    if revision:
        if revision != report["revision"]:
            frappe.throw(_("The template or affected items changed. Preview again."))
        if report["errors"]:
            frappe.throw(_("Resolve all invalid values and duplicate specifications before applying."))
        template.flags.hpi_specification_migration = True
        template.save()
        # Clear old signatures first, so valid signature swaps cannot trip the unique index.
        for item, _rows, _signature in updates:
            frappe.db.set_value("Item", item.name, SIGNATURE_FIELD, None, update_modified=False)
        for item, rows, signature in updates:
            update_item_rows(item, rows, signature)
    return report


def plan_rows(item, definitions, factors):
    by_key = {row["attribute_key"]: row for row in definitions}
    incoming = []
    for old in item.get(VALUES_FIELD):
        key = old.attribute_key
        if key not in by_key:
            frappe.throw(_("Existing specification {0} is absent from the proposed template.").format(key))
        target = by_key[key]
        value = old.attribute_value
        if value and (old.unit or "") != target["unit"]:
            if key not in factors or old.value_kind not in NUMBER_PATTERNS or target["value_kind"] not in NUMBER_PATTERNS:
                frappe.throw(_("A numeric conversion factor is required for {0}.").format(key))
            with localcontext() as context:
                context.prec = 300
                value = format(Decimal(value) * Decimal(factors[key]), "f")
            if "." in value:
                value = value.rstrip("0").rstrip(".")
        incoming.append({"attribute_key": key, "attribute_value": value})
    existing_keys = {row["attribute_key"] for row in incoming}
    applicable = [row for row in definitions if not row["retired"] or row["attribute_key"] in existing_keys]
    return prepare_values(incoming, applicable, allow_missing=True)


def update_item_rows(item, rows, signature):
    existing = {row.attribute_key: row for row in item.get(VALUES_FIELD)}
    timestamp = now()
    for index, fields in enumerate(rows, 1):
        row = existing.get(fields["attribute_key"])
        if row:
            row.update(fields)
            row.idx = index
            row.modified = timestamp
            row.modified_by = frappe.session.user
            row.db_update()
        else:
            row = item.append(VALUES_FIELD, fields)
            row.idx = index
            row.owner = row.modified_by = frappe.session.user
            row.creation = row.modified = timestamp
            row.db_insert()
    frappe.db.set_value("Item", item.name, SIGNATURE_FIELD, signature, modified=timestamp)
