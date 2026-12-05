import hashlib
import json
import re
from unicodedata import normalize

import frappe
from frappe import _
from frappe.utils import cint

TYPE_DOCTYPE = "HPI Item Coding Type"
KINDS = {"Text", "Integer", "Decimal", "Choice"}
KEY = re.compile(r"[a-z][a-z0-9_]{0,39}")
NUMBER_PATTERNS = {
    "Integer": re.compile(r"[+-]?[0-9]+"),
    "Decimal": re.compile(r"[+-]?[0-9]+(?:\.[0-9]+)?"),
}
SPEC_FIELDS = ("attribute_key", "attribute_label", "value_kind", "unit", "required_value", "choices", "retired")


def get_prefix(family_code, subfamily_code):
    for label, code in ((_("Family code"), family_code), (_("Subfamily code"), subfamily_code)):
        if not isinstance(code, str) or not re.fullmatch(r"[0-9]{3}", code):
            frappe.throw(_("{0} must contain exactly three ASCII digits.").format(label))
    return family_code + subfamily_code


def get_specifications(coding_type):
    return [normalize_definition(row) for row in coding_type.specifications]


def active_specifications(coding_type):
    return [row for row in get_specifications(coding_type) if not row["retired"]]


def normalize_definition(row):
    definition = {field: (row.get(field) or "").strip() for field in SPEC_FIELDS if field not in ("required_value", "retired")}
    definition["retired"] = cint(row.get("retired"))
    definition["required_value"] = 0 if definition["retired"] else cint(row.required_value)
    options = [option.strip() for option in definition["choices"].splitlines() if option.strip()]
    definition["choices"] = "\n".join(options)
    return definition


def validate_definitions(doc):
    keys = set()
    for row in doc.specifications:
        definition = normalize_definition(row)
        key = definition["attribute_key"]
        kind = definition["value_kind"]
        options = definition["choices"].splitlines()
        if not KEY.fullmatch(key) or key in keys:
            frappe.throw(
                _(
                    "Row {0}: use a unique lowercase key starting with a letter (letters, digits, underscores)."
                ).format(row.idx)
            )
        if not definition["attribute_label"] or kind not in KINDS:
            frappe.throw(_("Row {0}: enter a label and select a valid value type.").format(row.idx))
        if kind == "Choice" and (
            not options
            or len(options) != len(set(options))
            or any(len(option) > 140 or "<" in option or ">" in option for option in options)
        ):
            frappe.throw(
                _(
                    "Row {0}: enter distinct plain-text choices, one per line, with up to 140 characters each."
                ).format(row.idx)
            )
        if kind != "Choice" and options:
            frappe.throw(_("Row {0}: choices are only available for Choice fields.").format(row.idx))
        row.update(definition)
        keys.add(key)


def prepare_values(incoming, definitions, allow_missing=False):
    """Return server-owned rows in template order, with validated user values."""
    definitions_by_key = {row.get("attribute_key"): row for row in definitions}
    by_key = {}
    for row in incoming:
        key = row.get("attribute_key")
        value = row.get("attribute_value")
        if not key and (value is None or value == ""):
            continue
        if key not in definitions_by_key or key in by_key:
            frappe.throw(
                _("Invalid or repeated technical specification key: {0}.").format(
                    frappe.utils.escape_html(str(key or ""))
                )
            )
        by_key[key] = value

    result = []
    for row in definitions:
        key = row.get("attribute_key")
        fields = {field: row.get(field) for field in SPEC_FIELDS}
        fields["attribute_value"] = validate_value(fields, by_key.get(key), allow_missing)
        fields["search_value"] = canonical_value(fields["value_kind"], fields["attribute_value"])
        result.append(fields)
    return result


def validate_value(definition, raw_value, allow_missing=False):
    label = frappe.utils.escape_html(definition["attribute_label"])
    kind = definition["value_kind"]
    value = str(raw_value).strip() if raw_value is not None else ""
    if not value:
        if definition["required_value"] and not allow_missing:
            frappe.throw(_("Enter a value for {0}.").format(label))
        return ""
    if len(value) > 140:
        frappe.throw(_("{0} must have at most 140 characters.").format(label))
    if "<" in value or ">" in value:
        frappe.throw(_("Use plain text without angle brackets for {0}.").format(label))
    if kind in NUMBER_PATTERNS and not NUMBER_PATTERNS[kind].fullmatch(value):
        frappe.throw(
            _("{0} must be a valid {1}. Use ASCII digits and a dot for decimals.").format(label, _(kind))
        )
    if kind == "Choice" and value not in (definition["choices"] or "").splitlines():
        frappe.throw(_("Select one of the configured choices for {0}.").format(label))
    return value


def missing_required(rows):
    return any(row.get("required_value") and not row.get("attribute_value") for row in rows)


def technical_signature(doc, type_name, rows):
    if doc.has_variants or missing_required(rows):
        return None
    values = sorted(
        (row.get("attribute_key"), canonical_value(row.get("value_kind"), row.get("attribute_value")))
        for row in rows
        if row.get("attribute_value") and not row.get("retired")
    )
    if not values:
        return None
    variant = None
    if doc.variant_of:
        variant = (
            doc.variant_of,
            doc.get("manufacturer"),
            doc.get("manufacturer_part_no"),
            sorted((row.attribute, row.attribute_value) for row in doc.attributes),
        )
    data = json.dumps([type_name, variant, values], ensure_ascii=False, separators=(",", ":"))
    return hashlib.sha256(data.encode("utf-8")).hexdigest()


def canonical_value(kind, value):
    if not value:
        return ""
    if kind not in NUMBER_PATTERNS:
        return normalize("NFC", value)
    whole, _, fraction = value.lstrip("+-").partition(".")
    whole = whole.lstrip("0") or "0"
    fraction = fraction.rstrip("0")
    number = f"{whole}.{fraction}" if fraction else whole
    return "-" + number if value.startswith("-") and number != "0" else number
