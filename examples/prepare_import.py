"""Convert catalog and specification CSV exports to JSON for the Bench import commands."""

import argparse
import csv
import json
import re
from pathlib import Path

GROUP = re.compile(r"([0-9]{6})\s*\|\s*(\S.*)")
CODE = re.compile(r"[0-9]{10}")
ITEM_CHECK_FIELDS = {"is_stock_item", "is_fixed_asset", "is_purchase_item", "is_sales_item"}


def read_rows(path, required_headers):
    with Path(path).open(encoding="utf-8-sig", newline="") as source:
        reader = csv.DictReader(source)
        if not required_headers.issubset(reader.fieldnames or []):
            missing = sorted(required_headers - set(reader.fieldnames or []))
            raise ValueError(f"{path}: missing columns {', '.join(missing)}")
        for row in reader:
            if None in row or any(value is None for value in row.values()):
                raise ValueError(f"{path}: malformed CSV row ending at line {reader.line_num}")
            cleaned = {key: value.strip() for key, value in row.items()}
            if any(cleaned.values()):
                yield cleaned


def check_value(value, field):
    if value not in {"0", "1"}:
        raise ValueError(f"{field} must be 0 or 1: {value!r}")
    return int(value)


def catalog(items_path, values_path):
    records = {}
    for row in read_rows(items_path, {"item_code", "item_name", "stock_uom"}):
        code = row["item_code"]
        if not CODE.fullmatch(code) or code in records:
            raise ValueError(f"Invalid or repeated Item Code: {code!r}; preserve leading zeros in Excel.")
        if not row["item_name"] or not row["stock_uom"]:
            raise ValueError(f"{code}: Item Name and Stock UOM are required.")
        item = {key: value for key, value in row.items() if value}
        for key in item.keys() & ITEM_CHECK_FIELDS:
            item[key] = check_value(item[key], key)
        item["specifications"] = []
        records[code] = item
    if values_path:
        for row in read_rows(values_path, {"item_code", "attribute_key", "attribute_value"}):
            code = row.pop("item_code")
            if code not in records:
                raise ValueError(
                    f"Technical value references an Item Code missing from the catalog: {code!r}."
                )
            records[code]["specifications"].append(row)
    return list(records.values())


def types(path):
    records = {}
    headers = {"item_group", "attribute_key", "attribute_label", "value_kind"}
    for row in read_rows(path, headers):
        group = row.pop("item_group")
        match = GROUP.fullmatch(group)
        if not match:
            raise ValueError(f"Use the exact six-digit Item Group name with its title: {group!r}.")
        prefix, title = match.groups()
        if group not in records:
            records[group] = {
                "type_title": title,
                "family_code": prefix[:3],
                "subfamily_code": prefix[3:],
                "item_group": group,
                "specifications": [],
            }
        records[group]["specifications"].append(
            {
                "attribute_key": row["attribute_key"],
                "attribute_label": row["attribute_label"],
                "value_kind": row["value_kind"],
                "unit": row.get("unit", ""),
                "required_value": check_value(row.get("required_value") or "0", "required_value"),
                "choices": row.get("choices", ""),
            }
        )
    return list(records.values())


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    catalog_command = commands.add_parser("catalog")
    catalog_command.add_argument("--items", required=True)
    catalog_command.add_argument("--values")
    catalog_command.add_argument("--output", required=True)
    types_command = commands.add_parser("types")
    types_command.add_argument("--specifications", required=True)
    types_command.add_argument("--output", required=True)
    args = parser.parse_args()
    try:
        records = (
            catalog(args.items, args.values) if args.command == "catalog" else types(args.specifications)
        )
        Path(args.output).write_text(
            json.dumps(records, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
        )
    except (OSError, ValueError) as error:
        parser.error(str(error))
    print(f"Wrote {len(records)} records to {args.output}.")


if __name__ == "__main__":
    main()
