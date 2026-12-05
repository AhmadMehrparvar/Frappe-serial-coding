import csv
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

import frappe
from frappe.core.doctype.data_import.importer import INSERT, Importer
from frappe.tests.classes import IntegrationTestCase
from frappe.utils.nestedset import get_root_of

from hamers_item_coding.catalog import PREFIX_DOCTYPE, import_existing_catalog, validate_group
from hamers_item_coding.search import find_items
from hamers_item_coding.series import lock_series, series_key
from hamers_item_coding.setup import LEGACY_CODE_FIELD, TYPE_FIELD, VALUES_FIELD
from hamers_item_coding.specifications import TYPE_DOCTYPE, get_prefix


class TestItemCoding(IntegrationTestCase):
    def setUp(self):
        super().setUp()
        self.uom = frappe.db.get_value("UOM", {"enabled": 1}, "name")
        root = get_root_of("Item Group")
        self.assertTrue(root and self.uom, "Load ERPNext Item Groups and UOMs on the test site.")
        family = "999 | HPI test family"
        if not frappe.db.exists("Item Group", family):
            self.make_group(family, root, is_group=1)
        prefixes = (f"999{number:03}" for number in range(1, 1000))
        self.prefix = next(
            prefix for prefix in prefixes
            if not frappe.db.exists("Item Group", f"{prefix} | HPI test group")
        )
        self.group = self.make_group(f"{self.prefix} | HPI test group", family).name

    def make_group(self, name, parent, is_group=0):
        return frappe.get_doc(
            {
                "doctype": "Item Group",
                "item_group_name": name,
                "parent_item_group": parent,
                "is_group": is_group,
            }
        ).insert()

    def make_type(self, migration_status="Pending", historical_floor=0):
        return frappe.get_doc(
            {
                "doctype": TYPE_DOCTYPE,
                "type_title": f"Test coding type {self.prefix}",
                "family_code": self.prefix[:3],
                "subfamily_code": self.prefix[3:],
                "item_group": self.group,
                "migration_status": migration_status,
                "historical_floor": historical_floor,
                "specifications": [
                    {
                        "attribute_key": "size",
                        "attribute_label": "Size",
                        "value_kind": "Decimal",
                        "unit": "mm",
                        "required_value": 1,
                    }
                ],
            }
        ).insert()

    def make_item(self, value="0", **overrides):
        fields = {
            "doctype": "Item",
            "item_name": "Coding integration test Item",
            "item_group": self.group,
            "stock_uom": self.uom,
            "is_stock_item": 0,
            TYPE_FIELD: self.prefix,
            VALUES_FIELD: [{"attribute_key": "size", "attribute_value": value}],
        }
        fields.update(overrides)
        return frappe.get_doc(fields).insert()

    def test_issue_store_and_update_item(self):
        coding_type = self.make_type()
        start = lock_series(self.prefix)
        first = self.make_item(item_code="CLIENT-CODE")
        second = self.make_item("12.5")
        self.assertEqual(first.name, self.prefix + f"{start + 1:04}")
        self.assertEqual(first.item_code, first.name)
        self.assertEqual(second.name, self.prefix + f"{start + 2:04}")
        self.assertEqual(first.get(VALUES_FIELD)[0].attribute_value, "0")

        coding_type.reload()
        coding_type.specifications[0].attribute_label = "New label for new Items"
        coding_type.save()
        old_row = first.get(VALUES_FIELD)[0]
        old_row.attribute_value = "9"
        first.save()
        first.reload()
        row = first.get(VALUES_FIELD)[0]
        self.assertEqual((row.name, row.attribute_label, row.attribute_value), (old_row.name, "Size", "9"))
        self.assertEqual(self.make_item().get(VALUES_FIELD)[0].attribute_label, "New label for new Items")
        with self.assertRaises(frappe.ValidationError):
            frappe.rename_doc("Item", first.name, "CHANGED")

    def test_invalid_specification_does_not_issue_code(self):
        self.make_type()
        start = lock_series(self.prefix)
        for bad in ("", "twelve", "12,5"):
            with self.subTest(value=bad), self.assertRaises(frappe.ValidationError):
                self.make_item(bad)
        self.assertEqual(lock_series(self.prefix), start)

    def test_late_insert_failure_rolls_back_the_series(self):
        self.make_type()
        frappe.db.savepoint("failed_item_insert")
        # Simulate a competing naming rule after the serial has been reserved.
        with patch("frappe.model.naming.validate_name", return_value="OVERRIDDEN"):
            with self.assertRaises(frappe.ValidationError):
                self.make_item()
        frappe.db.rollback(save_point="failed_item_insert")
        self.assertEqual(lock_series(self.prefix), 0)
        self.assertEqual(self.make_item().name, self.prefix + "0001")

    def test_deleting_an_item_does_not_free_its_code(self):
        self.make_type()
        first = self.make_item()
        frappe.delete_doc("Item", first.name)
        self.assertEqual(self.make_item().name, self.prefix + "0002")
        with self.assertRaises(frappe.ValidationError):
            frappe.rename_doc("Item Group", self.group, self.prefix + " | Renamed group")

    def test_legacy_highest_suffix_sets_capacity(self):
        existing_code = self.prefix + "9998"
        # Seed an Item that already existed before this coding type was set up.
        legacy = frappe.get_doc(
            {
                "doctype": "Item",
                "name": existing_code,
                "item_code": existing_code,
                "item_name": "Legacy coding integration test Item",
                "item_group": self.group,
                "stock_uom": self.uom,
            }
        )
        legacy.db_insert()
        coding_type = self.make_type()
        with self.assertRaises(frappe.ValidationError):
            self.make_item()
        coding_type.migration_status = "Complete"
        coding_type.save()
        self.assertEqual(self.make_item().name, self.prefix + "9999")
        with self.assertRaises(frappe.ValidationError):
            self.make_item()
        self.assertEqual(lock_series(self.prefix), 9999)
        legacy.description = "Existing Items are still editable."
        legacy.save()

    def test_duplicate_specifications_do_not_issue_code(self):
        self.make_type()
        first = self.make_item("20.00")
        current = lock_series(self.prefix)
        with self.assertRaises(frappe.ValidationError):
            self.make_item("+020")
        self.assertEqual(lock_series(self.prefix), current)
        self.assertNotEqual(self.make_item("25").name, first.name)

    def test_material_request_search_matches_purchase_rules(self):
        self.make_type()
        eligible = self.make_item("1", is_purchase_item=1)
        self.make_item("2", is_purchase_item=0)
        self.make_item("3", is_purchase_item=1, end_of_life="2000-01-01")

        result = find_items(
            coding_type=self.prefix,
            specs="[]",
            target="Material Request",
            material_request_type="Purchase",
        )
        self.assertEqual([row.name for row in result["items"]], [eligible.name])
        self.assertFalse(result["has_more"])

    def test_initial_catalog_preserves_code_and_accepts_missing_historical_values(self):
        coding_type = self.make_type(migration_status="Open")
        code = self.prefix + "0042"
        with TemporaryDirectory() as working_dir:
            path = Path(working_dir) / "catalog.json"
            path.write_text(
                json.dumps(
                    [
                        {
                            "item_code": code,
                            "item_name": "Approved catalog Item",
                            "stock_uom": self.uom,
                            "is_stock_item": 0,
                        }
                    ]
                ),
                encoding="utf-8",
            )
            self.assertEqual(import_existing_catalog(path), {"created": 1, "existing": 0})
            self.assertEqual(import_existing_catalog(path), {"created": 0, "existing": 1})
        self.assertEqual(frappe.get_doc("Item", code).item_code, code)
        coding_type.migration_status = "Complete"
        coding_type.save()
        self.assertEqual(self.make_item().name, self.prefix + "0043")

    def test_new_family_leaf_and_mapping_through_data_import(self):
        with TemporaryDirectory() as working_dir:
            directory = Path(working_dir)
            parent = self.import_record(directory, "Item Group", {
                "item_group_name": "Imported Persian family خانواده",
                "parent_item_group": get_root_of("Item Group"),
                "is_group": 1,
            })
            leaf = self.import_record(directory, "Item Group", {
                "item_group_name": "Imported Persian leaf زیرگروه",
                "parent_item_group": parent.name,
            })
            coding_type = self.import_record(directory, TYPE_DOCTYPE, {
                "type_title": "نام مصوب",
                "family_code": "098",
                "subfamily_code": "009",
                "item_group": leaf.name,
            })
            item = self.import_record(directory, "Item", {
                "item_name": "Imported test Item",
                "item_group": leaf.name,
                "stock_uom": self.uom,
                "is_stock_item": 0,
            })
            self.assertEqual(coding_type.name, "098009")
            self.assertEqual(item.name, "0980090001")
            self.assertEqual(item.get(TYPE_FIELD), coding_type.name)

    def test_invalid_and_retired_prefixes_are_rejected(self):
        self.assertEqual(get_prefix("098", "009"), "098009")
        with self.assertRaises(frappe.ValidationError):
            get_prefix("۰۹۸", "009")
        self.prefix = "040001"
        with self.assertRaises(frappe.ValidationError):
            self.make_type()

    def test_unassigned_group_cannot_issue(self):
        with self.assertRaises(frappe.ValidationError):
            self.make_item(**{TYPE_FIELD: None})

    def test_baseline_prefix_requires_the_approved_leaf_and_parent(self):
        group = frappe.get_doc("Item Group", self.group)
        frappe.get_doc(
            doctype=PREFIX_DOCTYPE,
            prefix=self.prefix,
            expected_leaf="Former approved leaf",
            expected_parent=group.parent_item_group,
        ).insert()
        with self.assertRaises(frappe.ValidationError):
            self.make_type()

    def test_reassigned_item_group_cannot_replace_a_reconciled_type(self):
        coding_type = self.make_type()
        self.make_item()
        family = frappe.db.get_value("Item Group", self.group, "parent_item_group")
        replacement = self.make_group(f"{self.prefix} | Replacement HPI group", family)
        coding_type.reload()
        coding_type.item_group = replacement.name
        with self.assertRaises(frappe.ValidationError):
            coding_type.save()
        validate_group(self.group, self.prefix)

    def test_baseline_prefix_with_zero_floor_requires_reconciliation(self):
        group = frappe.get_doc("Item Group", self.group)
        frappe.get_doc(
            doctype=PREFIX_DOCTYPE, prefix=self.prefix,
            expected_leaf=group.name, expected_parent=group.parent_item_group,
        ).insert()
        coding_type = self.make_type()
        with self.assertRaises(frappe.ValidationError):
            self.make_item()
        self.assertEqual(lock_series(self.prefix), 0)
        coding_type.migration_status = "Complete"
        coding_type.save()
        self.assertEqual(self.make_item().name, self.prefix + "0001")

    def test_reconciliation_applies_the_approved_floor_and_closes_migration(self):
        coding_type = self.make_type(migration_status="Open", historical_floor=125)
        with self.assertRaises(frappe.ValidationError):
            self.make_item()
        coding_type.migration_status = "Complete"
        coding_type.save()
        self.assertEqual(self.make_item().name, self.prefix + "0126")
        coding_type.migration_status = "Open"
        with self.assertRaises(frappe.ValidationError):
            coding_type.save()

    def test_existing_counter_without_an_assignment_requires_evidence(self):
        series = frappe.qb.DocType("Series")
        frappe.qb.into(series).columns(series.name, series.current).insert(
            series_key(self.prefix), 42
        ).run()
        coding_type = self.make_type()
        self.assertTrue(coding_type.ownership_conflict)
        with self.assertRaises(frappe.ValidationError):
            self.make_item()
        coding_type.ownership_evidence = "Synthetic approved reconciliation record"
        coding_type.save()
        self.assertEqual(self.make_item().name, self.prefix + "0043")

    def test_conflicting_historical_leaf_blocks_issuance_even_with_evidence(self):
        other = self.make_group("Former " + self.group, get_root_of("Item Group"))
        code = self.prefix + "0021"
        frappe.get_doc(
            doctype="Item", name=code, item_code=code, item_name="Former item",
            item_group=other.name, stock_uom=self.uom,
        ).db_insert()
        coding_type = self.make_type()
        self.assertTrue(coding_type.ownership_conflict)
        with self.assertRaises(frappe.ValidationError):
            self.make_item()
        coding_type.ownership_evidence = "Synthetic reconciliation reference"
        with self.assertRaises(frappe.ValidationError):
            coding_type.save()
        self.assertEqual(lock_series(self.prefix), 21)

    def test_first_daily_issue_closes_legacy_import_for_a_new_prefix(self):
        coding_type = self.make_type()
        self.assertEqual(self.make_item().name, self.prefix + "0001")
        self.assertEqual(coding_type.reload().migration_status, "Complete")

    def test_legacy_field_requires_native_import(self):
        self.make_type(migration_status="Open")
        with self.assertRaises(frappe.ValidationError):
            self.make_item(**{LEGACY_CODE_FIELD: self.prefix + "0042"})
        self.assertEqual(lock_series(self.prefix), 0)

    def import_record(self, directory, doctype, fields):
        path = directory / "items.csv"
        meta = frappe.get_meta(doctype)
        with path.open("w", newline="", encoding="utf-8") as output:
            writer = csv.writer(output)
            writer.writerow([meta.get_label(field) for field in fields])
            writer.writerow(fields.values())
        data_import = frappe.get_doc(doctype="Data Import", reference_doctype=doctype, import_type=INSERT)
        importer = Importer(doctype, data_import=data_import, file_path=str(path), console=True)
        with patch.dict(frappe.flags):
            importer.before_import()
            (payload,) = importer.import_file.get_payloads_for_import()
            doc, _ = importer.process_doc(payload.doc)
            return doc

    def test_native_import_can_use_an_approved_legacy_code(self):
        self.make_type(migration_status="Open", historical_floor=125)
        code = self.prefix + "0140"
        with TemporaryDirectory() as working_dir:
            item = self.import_record(Path(working_dir), "Item", {
                "item_name": "Imported test Item",
                "item_group": self.group,
                "stock_uom": self.uom,
                "is_stock_item": 0,
                LEGACY_CODE_FIELD: code,
            })
        self.assertEqual((item.name, item.item_code), (code, code))
        self.assertFalse(item.reload().get(LEGACY_CODE_FIELD))
        coding_type = frappe.get_doc(TYPE_DOCTYPE, self.prefix)
        coding_type.migration_status = "Complete"
        coding_type.save()
        self.assertEqual(self.make_item().name, self.prefix + "0141")
