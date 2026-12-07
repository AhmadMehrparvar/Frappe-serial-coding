import csv
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

import frappe
from frappe.core.doctype.data_import.importer import INSERT, UPDATE, Importer
from frappe.tests.classes import IntegrationTestCase
from frappe.utils.nestedset import get_root_of

from hamers_item_coding.allocation import DOCTYPE as ALLOCATION_DOCTYPE
from hamers_item_coding.allocation import insert_allocation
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

    def test_managed_item_rejects_reclassification_on_save_and_data_import(self):
        coding_type = self.make_type()
        item = self.make_item()
        source_group = self.group
        self.prefix = "998" + self.prefix[3:]
        parent = self.make_group("998 | HPI destination family", get_root_of("Item Group"), is_group=1)
        self.group = self.make_group(f"{self.prefix} | HPI destination leaf", parent.name).name
        destination = self.make_type()

        for field, value, message in (
            ("item_group", self.group, "Item Code and Item Group cannot be changed"),
            (TYPE_FIELD, destination.name, "Item Coding Type cannot be changed"),
            ("item_code", destination.name + "0001", "Item Code and Item Group cannot be changed"),
        ):
            with self.subTest(field=field):
                item.reload().set(field, value)
                with self.assertRaisesRegex(frappe.ValidationError, message):
                    item.save()

        with TemporaryDirectory() as working_dir:
            with self.assertRaisesRegex(frappe.ValidationError, "Item Code and Item Group cannot be changed"):
                self.import_record(
                    Path(working_dir), "Item", {"item_code": item.name, "item_group": self.group}, import_type=UPDATE
                )
        item.reload()
        self.assertEqual((item.item_group, item.get(TYPE_FIELD), item.item_code), (source_group, coding_type.name, item.name))
        self.assertEqual(lock_series(coding_type.name), 1)
        self.assertEqual(lock_series(destination.name), 0)

    def test_managed_item_and_approved_groups_reject_native_rename_and_merge(self):
        coding_type = self.make_type()
        first = self.make_item()
        second = self.make_item("2")
        for target, merge in (("SPRINT1-RENAME-TARGET", False), (second.name, True)):
            with self.subTest(doctype="Item", merge=merge):
                with self.assertRaisesRegex(frappe.ValidationError, "cannot be renamed or merged"):
                    frappe.rename_doc("Item", first.name, target, merge=merge)

        root = get_root_of("Item Group")
        for source, parent, is_group in (
            (self.group, coding_type.approved_parent_group, 0),
            (coding_type.approved_parent_group, root, 1),
        ):
            target = self.make_group("Unapproved " + source, parent, is_group=is_group).name
            with self.subTest(doctype="Item Group", source=source):
                with self.assertRaisesRegex(frappe.ValidationError, "requires a formal migration"):
                    frappe.rename_doc("Item Group", source, source + " corrected")
                with self.assertRaisesRegex(frappe.ValidationError, "requires a formal migration"):
                    frappe.rename_doc("Item Group", source, target, merge=True)
                with self.assertRaisesRegex(frappe.ValidationError, "requires a formal migration"):
                    frappe.rename_doc("Item Group", target, source, merge=True)

        self.assertEqual(first.reload().item_code, first.name)
        self.assertEqual(second.reload().item_code, second.name)
        self.assertEqual(coding_type.reload().item_group, self.group)
        self.assertEqual(lock_series(self.prefix), 2)

    def test_daily_allocator_skips_a_reserved_code(self):
        self.make_type()
        reserved = self.prefix + "0001"
        insert_allocation(
            code=reserved,
            item_group=self.group,
            state="Reserved",
            source_id="sprint1-reservation",
            evidence="Synthetic archived Item",
        )

        item = self.make_item()
        self.assertEqual(item.name, self.prefix + "0002")
        self.assertEqual(lock_series(self.prefix), 2)
        self.assertEqual(frappe.db.get_value(ALLOCATION_DOCTYPE, reserved, "state"), "Reserved")
        self.assertEqual(frappe.db.get_value(ALLOCATION_DOCTYPE, item.name, "state"), "Issued")
        self.assertFalse(frappe.db.exists("Item", reserved))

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

    def import_record(self, directory, doctype, fields, *, import_type=INSERT):
        path = directory / "items.csv"
        meta = frappe.get_meta(doctype)
        with path.open("w", newline="", encoding="utf-8") as output:
            writer = csv.writer(output)
            writer.writerow([meta.get_label(field) for field in fields])
            writer.writerow(fields.values())
        data_import = frappe.get_doc(doctype="Data Import", reference_doctype=doctype, import_type=import_type)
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

    def test_explicit_specification_migration_updates_existing_item(self):
        from hamers_item_coding.specification_migration import apply, preview
        from hamers_item_coding.specifications import get_specifications

        coding_type = self.make_type()
        item = self.make_item("25")
        row_name = item.get(VALUES_FIELD)[0].name
        definitions = get_specifications(coding_type)
        definitions[0]["unit"] = "cm"
        definitions.append({
            "attribute_key": "finish", "attribute_label": "Finish", "value_kind": "Choice",
            "required_value": 1, "choices": "A\nB",
        })
        report = preview(self.prefix, definitions, {"size": "0.1"})
        self.assertFalse(report["errors"])
        self.assertEqual(report["incomplete"], [{"item": item.name, "keys": ["finish"]}])
        self.assertEqual(item.reload().get(VALUES_FIELD)[0].attribute_value, "25")
        apply(self.prefix, definitions, report["revision"], {"size": "0.1"})
        size, finish = item.reload().get(VALUES_FIELD)
        self.assertEqual((size.name, size.unit, size.attribute_value, size.search_value), (row_name, "cm", "2.5", "2.5"))
        self.assertFalse(finish.attribute_value)
        self.assertEqual(item.stock_uom, self.uom)
        item.description = "Routine edit before technical data is complete"
        item.save()
        self.assertEqual(find_items(
            coding_type=self.prefix, specs='[{"attribute_key":"size","value":"2.5"}]',
            target="Material Request", material_request_type="Purchase",
        )["items"][0].name, item.name)

    def test_specification_preview_blocks_duplicates_and_stale_apply(self):
        from hamers_item_coding.specification_migration import apply, preview
        from hamers_item_coding.specifications import get_specifications

        coding_type = self.make_type()
        item = self.make_item("25")
        self.make_item("2.5")
        definitions = get_specifications(coding_type)
        report = preview(self.prefix, definitions)
        item.description = "Changed after preview"
        item.save()
        with self.assertRaises(frappe.ValidationError):
            apply(self.prefix, definitions, report["revision"])

        # Represent an older snapshot whose units differ from the current template.
        frappe.db.set_value(item.get(VALUES_FIELD)[0].doctype, item.get(VALUES_FIELD)[0].name, "unit", "m")
        report = preview(self.prefix, definitions, {"size": "0.1"})
        self.assertTrue(report["errors"])
        with self.assertRaises(frappe.ValidationError):
            apply(self.prefix, definitions, report["revision"], {"size": "0.1"})

    def test_synchronization_expands_five_choices_to_eleven_without_creating_items(self):
        from hamers_item_coding.specification_migration import apply, preview
        from hamers_item_coding.specifications import get_specifications

        coding_type = self.make_type()
        definition = coding_type.specifications[0]
        definition.value_kind = "Choice"
        definition.choices = "\n".join(str(index) for index in range(1, 6))
        coding_type.save()
        item = self.make_item("2")
        before = frappe.db.count("Item", {TYPE_FIELD: self.prefix})
        definitions = get_specifications(coding_type.reload())
        definitions[0]["choices"] = "\n".join(str(index) for index in range(1, 12))
        report = preview(self.prefix, definitions)
        apply(self.prefix, definitions, report["revision"])
        self.assertEqual(frappe.db.count("Item", {TYPE_FIELD: self.prefix}), before)
        row = item.reload().get(VALUES_FIELD)[0]
        self.assertEqual(row.attribute_value, "2")
        self.assertEqual(len(row.choices.splitlines()), 11)
        row.attribute_value = "11"
        item.save()
        self.assertEqual(self.make_item("10").get(VALUES_FIELD)[0].attribute_value, "10")

    def test_staged_historical_import_requires_evidence_and_preserves_history(self):
        from hamers_item_coding.historical_import import apply, approve_reservation, preview

        coding_type = self.make_type(historical_floor=140)
        coding_type.migration_status = "Complete"
        coding_type.save()
        row = {
            "code": self.prefix + "0098", "item_group": self.group, "source_reference": self.prefix + "/archive/98",
            "item_name": "Archived item", "stock_uom": self.uom,
        }
        higher = {**row, "code": self.prefix + "0180", "source_reference": self.prefix + "/archive/180"}
        batch = frappe.get_doc(doctype="HPI Historical Import", title="Historical integration test",
                               records=frappe.as_json([row, higher])).insert()
        result = preview(batch.name)
        revision = result["revision"]
        self.assertEqual([r["status"] for r in result["rows"]], ["Needs evidence", "Ready"])
        approve_reservation(batch.name, 1, revision, "Verified original warehouse register, entry 98")
        self.assertEqual([r["status"] for r in apply(batch.name, revision)["rows"]], ["Imported", "Imported"])
        self.assertEqual(lock_series(self.prefix), 180)
        self.assertEqual(self.make_item("8").name, self.prefix + "0181")
        frappe.delete_doc("Item", row["code"])
        self.assertEqual(apply(batch.name, revision)["rows"][0]["status"], "Already imported")
        self.assertFalse(frappe.db.exists("Item", row["code"]))
        batch.reload().records = frappe.as_json([{**row, "item_name": "Different item"}])
        batch.save()
        self.assertEqual(preview(batch.name)["rows"][0]["status"], "Rejected")

    def test_staged_historical_import_rolls_back_rejected_row(self):
        from hamers_item_coding.allocation import DOCTYPE
        from hamers_item_coding.historical_import import apply, preview

        self.make_type()
        self.make_item("42")
        row = {
            "code": self.prefix + "0009", "item_group": self.group, "source_reference": self.prefix + "/rejected",
            "item_name": "Archived item", "stock_uom": self.uom,
        }
        batch = frappe.get_doc(doctype="HPI Historical Import", title="Rejected integration test",
                               records=frappe.as_json([row])).insert()
        revision = preview(batch.name)["revision"]
        with patch("frappe.model.naming.validate_name", return_value="OVERRIDDEN"):
            self.assertEqual(apply(batch.name, revision)["rows"][0]["status"], "Rejected")
        self.assertFalse(frappe.db.exists(DOCTYPE, row["code"]))
        self.assertEqual(lock_series(self.prefix), 1)
        self.assertEqual(apply(batch.name, revision)["rows"][0]["status"], "Imported")

    def test_native_historical_staging_persists_outcomes_and_retries_only_rejected(self):
        from hamers_item_coding.historical_import import BATCH, ROW, apply, preview

        self.make_type()
        batch = frappe.get_doc(doctype=BATCH, title="Native staging test").insert()
        fields = {
            "batch": batch.name, "item_group": self.group, "item_name": "Imported from a staging template",
            "stock_uom": self.uom, "source_reference": self.prefix + "/desk/one", "code": self.prefix + "0002",
        }
        with TemporaryDirectory() as working_dir:
            directory = Path(working_dir)
            first = self.import_record(directory, ROW, fields)
            second = self.import_record(directory, ROW, {
                **fields, "code": self.prefix + "0003",
                "source_reference": self.prefix + "/desk/two", "specifications": '{"invalid": true}',
            })
        result = preview(batch.name)
        self.assertEqual([row["status"] for row in result["rows"]], ["Ready", "Rejected"])
        apply(batch.name, result["revision"])
        self.assertEqual(first.reload().status, "Applied")
        self.assertEqual(second.reload().status, "Rejected")
        second.specifications = "[]"
        second.save()
        self.assertEqual(second.status, "Pending")
        result = apply(batch.name, preview(batch.name)["revision"])
        self.assertEqual([row["status"] for row in result["rows"]], ["Already imported", "Imported"])
        self.assertEqual(second.reload().status, "Applied")

    def test_native_specification_staging_preserves_untargeted_rows_and_retired_values(self):
        from hamers_item_coding.specification_import import DOCTYPE, apply, preview

        self.make_type()
        item = self.make_item("25")
        row_name = item.get(VALUES_FIELD)[0].name
        with TemporaryDirectory() as working_dir:
            directory = Path(working_dir)
            change = self.import_record(directory, DOCTYPE, {
                "coding_type": self.prefix, "operation": "Add", "attribute_key": "finish",
                "changes": '{"attribute_label": "Finish", "value_kind": "Text"}',
            })
            retire = self.import_record(directory, DOCTYPE, {
                "coding_type": self.prefix, "operation": "Retire", "attribute_key": "size",
            })
        self.assertEqual(apply(change.name, preview(change.name)["revision"])["status"], "Applied")
        self.assertEqual([row.attribute_key for row in item.reload().get(VALUES_FIELD)], ["size", "finish"])
        self.assertEqual(apply(retire.name, preview(retire.name)["revision"])["status"], "Applied")
        archived, active = item.reload().get(VALUES_FIELD)
        self.assertEqual((archived.name, archived.attribute_value, archived.retired), (row_name, "25", 1))
        self.assertEqual(active.attribute_key, "finish")
        self.assertEqual(apply(retire.name, "replay")["status"], "Applied")
        new_item = self.make_item(**{VALUES_FIELD: [{"attribute_key": "finish", "attribute_value": "Matte"}]})
        self.assertEqual([row.attribute_key for row in new_item.get(VALUES_FIELD)], ["finish"])

    def test_search_combines_filters_with_exact_text_values(self):
        coding_type = self.make_type()
        coding_type.append("specifications", {
            "attribute_key": "finish", "attribute_label": "Finish", "value_kind": "Text",
        })
        coding_type.save()

        def item(size, finish):
            return self.make_item(is_purchase_item=1, **{VALUES_FIELD: [
                {"attribute_key": "size", "attribute_value": size},
                {"attribute_key": "finish", "attribute_value": finish},
            ]})

        exact = item("25", "Matte")
        item("25", "matte")
        item("25", "Matté")
        item("26", "Matte")
        result = find_items(
            coding_type=self.prefix, target="Material Request", material_request_type="Purchase",
            specs=frappe.as_json([
                {"attribute_key": "size", "value": "25.00"},
                {"attribute_key": "finish", "value": "Matte"},
            ]),
        )
        self.assertEqual([row.name for row in result["items"]], [exact.name])
