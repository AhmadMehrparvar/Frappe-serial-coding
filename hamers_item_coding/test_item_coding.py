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
            and not frappe.db.exists(TYPE_DOCTYPE, prefix)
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
                        "meaning_key": "test_size",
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

    def test_catalog_baseline_staging_preserves_ownership_and_counter(self):
        from frappe.tests.classes.context_managers import set_user
        from hamers_item_coding.catalog_baseline_import import apply, preview

        parent = frappe.db.get_value("Item Group", self.group, "parent_item_group")
        with TemporaryDirectory() as working_dir:
            row = self.import_record(Path(working_dir), "HPI Catalog Baseline Import", {
                "prefix": self.prefix, "expected_parent": parent, "expected_leaf": self.group,
                "historical_floor": 12, "evidence": "Synthetic approval",
            })
        with set_user("Guest"), self.assertRaises(frappe.PermissionError):
            preview(row.name)
        first = preview(row.name)
        self.assertEqual(first["status"], "Ready")
        with self.assertRaisesRegex(frappe.ValidationError, "Preview again"):
            apply(row.name, "stale")
        self.assertEqual(apply(row.name, first["revision"])["status"], "Applied")
        snapshot = json.loads(frappe.db.get_value("HPI Catalog Baseline Import", row.name, "audit_snapshot"))
        self.assertIsNone(snapshot["before"])
        self.assertEqual(snapshot["after"]["historical_floor"], 12)
        self.assertEqual(snapshot["evidence"], "Synthetic approval")
        self.assertEqual(apply(row.name, first["revision"])["status"], "Applied")
        coding_type = self.make_type()
        self.assertEqual(coding_type.historical_floor, 12)
        coding_type.migration_status = "Complete"
        coding_type.save()
        self.assertEqual(self.make_item().name, self.prefix + "0013")
        rejected = frappe.get_doc(doctype="HPI Catalog Baseline Import", prefix=self.prefix,
                                  expected_parent=parent, expected_leaf=self.group,
                                  historical_floor=11, evidence="Synthetic approval").insert()
        self.assertEqual(preview(rejected.name)["status"], "Rejected")
        rejected.historical_floor = 15
        rejected.save()
        review = preview(rejected.name)
        self.assertEqual(apply(rejected.name, review["revision"])["status"], "Applied")
        self.assertEqual(lock_series(self.prefix), 15)
        self.assertEqual(self.make_item("2").name, self.prefix + "0016")
        other = self.make_group(f"{self.prefix} | conflicting leaf", parent)
        conflict = frappe.get_doc(doctype="HPI Catalog Baseline Import", prefix=self.prefix,
                                  expected_parent=parent, expected_leaf=other.name,
                                  historical_floor=15, evidence="Synthetic approval").insert()
        self.assertEqual(preview(conflict.name)["status"], "Rejected")
        retired = frappe.get_doc(doctype="HPI Catalog Baseline Import", prefix=self.prefix,
                                 expected_parent=parent, expected_leaf=self.group,
                                 historical_floor=15, retired=1, evidence="Synthetic approval").insert()
        self.assertEqual(apply(retired.name, preview(retired.name)["revision"])["status"], "Applied")
        with self.assertRaises(frappe.ValidationError):
            self.make_item("3")
        self.assertEqual(lock_series(self.prefix), 16)
        self.assertTrue(frappe.db.exists(ALLOCATION_DOCTYPE, self.prefix + "0016"))

    def test_catalog_baseline_retired_without_owner_remains_reserved(self):
        from hamers_item_coding.catalog_baseline_import import apply, preview

        zero_prefix = next(f"000{i:03}" for i in range(1000)
                           if not frappe.db.exists(PREFIX_DOCTYPE, f"000{i:03}")
                           and not frappe.db.exists(TYPE_DOCTYPE, f"000{i:03}"))
        zero_row = frappe.get_doc(doctype="HPI Catalog Baseline Import", prefix=zero_prefix,
                                  retired=1, evidence="Synthetic leading zeros").insert()
        zero_review = preview(zero_row.name)
        self.assertEqual(zero_review["prefix"], zero_prefix)
        apply(zero_row.name, zero_review["revision"])
        self.assertTrue(frappe.db.exists(PREFIX_DOCTYPE, zero_prefix))
        row = frappe.get_doc(doctype="HPI Catalog Baseline Import", prefix=self.prefix,
                             retired=1, evidence="Synthetic retired prefix").insert()
        review = preview(row.name)
        self.assertEqual(review["status"], "Ready")
        self.assertEqual(apply(row.name, review["revision"])["status"], "Applied")
        with self.assertRaisesRegex(frappe.ValidationError, "retired"):
            self.make_type()

    def make_variant_fixture(self, mapped=True):
        attribute = f"Stage1 Size {self.prefix}"
        frappe.get_doc(doctype="Item Attribute", attribute_name=attribute, item_attribute_values=[
            {"attribute_value": value, "abbr": f"s{value}{self.prefix}"} for value in ("1", "2", "3")
        ]).insert()
        coding_type = self.make_type()
        if mapped:
            coding_type.specifications[0].native_attribute = attribute
        coding_type.migration_status = "Complete"
        coding_type.save()
        template = self.make_item("1", has_variants=1, variant_based_on="Item Attribute",
                                  attributes=[{"attribute": attribute}])
        return coding_type, template, attribute

    def test_stage1_native_variant_mapping_and_duplicates(self):
        from frappe.tests.classes.context_managers import set_user

        coding_type, template, attribute = self.make_variant_fixture()
        create_route = frappe.override_whitelisted_method("erpnext.controllers.item_variant.create_variant")
        multiple_route = frappe.override_whitelisted_method(
            "erpnext.controllers.item_variant.enqueue_multiple_variant_creation"
        )
        self.assertEqual(create_route, "hamers_item_coding.variant_creation.create_variant")
        self.assertEqual(multiple_route, "hamers_item_coding.variant_creation.enqueue_multiple_variant_creation")
        first = frappe.call(create_route, item=template.name, args={attribute: "1"})
        first.insert()
        self.assertEqual(first.get(VALUES_FIELD)[0].attribute_value, "1")
        self.assertEqual(frappe.call(multiple_route, item=template.name, args={attribute: ["1", "2"]}), 1)
        second = frappe.get_doc("Item", {"variant_of": template.name, "name": ["!=", first.name]})
        self.assertEqual(second.get(VALUES_FIELD)[0].attribute_value, "2")
        before = lock_series(coding_type.name)
        second.get(VALUES_FIELD)[0].attribute_value = "1"
        with self.assertRaisesRegex(frappe.ValidationError, "conflicts with native"):
            second.save()
        self.assertEqual(second.reload().get(VALUES_FIELD)[0].attribute_value, "2")
        conflict = frappe.call(create_route, item=template.name, args={attribute: "3"})
        conflict.set(VALUES_FIELD, [{"attribute_key": "size", "attribute_value": "1"}])
        with self.assertRaisesRegex(frappe.ValidationError, "conflicts with native"):
            conflict.insert()
        duplicate = frappe.call(create_route, item=template.name, args={attribute: "1"})
        with self.assertRaises(frappe.ValidationError):
            duplicate.insert()
        self.assertEqual(lock_series(coding_type.name), before)
        with set_user("Guest"), self.assertRaises(frappe.PermissionError):
            frappe.call(create_route, item=template.name, args={attribute: "3"})
        with set_user("Guest"), self.assertRaises(frappe.PermissionError):
            frappe.call(multiple_route, item=template.name, args={attribute: ["3"]})
        with self.assertRaisesRegex(frappe.ValidationError, "more than 500"):
            frappe.call(multiple_route, item=template.name, args={attribute: ["1"] * 600})
        self.assertEqual(lock_series(coding_type.name), before)
        self.assertEqual(
            frappe.call(multiple_route, item=template.name, args={attribute: ["3"] * 10}),
            "queued",
        )
        queued_variant = frappe.db.get_value(
            "Item Variant Attribute", {"attribute": attribute, "attribute_value": "3"}, "parent"
        )
        self.assertEqual(frappe.get_doc("Item", queued_variant).get(VALUES_FIELD)[0].attribute_value, "3")

    def test_stage1_diagnostic_and_explicit_resolution(self):
        from erpnext.controllers.item_variant import create_variant
        from frappe.tests.classes.context_managers import set_user
        from hamers_item_coding.specification_migration import preview, apply
        from hamers_item_coding.specifications import get_specifications
        from hamers_item_coding.variant_resolution import resolve

        coding_type, template, attribute = self.make_variant_fixture(mapped=False)
        variant = create_variant(template.name, {attribute: "2"})
        variant.set(VALUES_FIELD, [{"attribute_key": "size", "attribute_value": "1"}])
        variant.insert()
        definitions = get_specifications(coding_type.reload())
        definitions[0]["native_attribute"] = attribute
        result = preview(coding_type.name, definitions)
        self.assertTrue(any(row.get("item") == variant.name for row in result["errors"]))
        with self.assertRaises(frappe.ValidationError):
            apply(coding_type.name, definitions, result["revision"])
        self.assertEqual(variant.reload().get(VALUES_FIELD)[0].attribute_value, "1")
        with self.assertRaisesRegex(frappe.ValidationError, "values changed"):
            resolve(variant.name, "size", attribute, "stale", "2", "Reviewed")
        with set_user("Guest"), self.assertRaises(frappe.PermissionError):
            resolve(variant.name, "size", attribute, "1", "2", "Reviewed")
        resolve(variant.name, "size", attribute, "1", "2", "Reviewed")
        self.assertEqual(variant.reload().get(VALUES_FIELD)[0].attribute_value, "2")
        result = preview(coding_type.name, definitions)
        self.assertFalse(result["errors"])
        apply(coding_type.name, definitions, result["revision"])
        self.assertEqual(coding_type.reload().specifications[0].native_attribute, attribute)

    def test_specification_migration_preview_endpoint_requires_coding_type_and_permission(self):
        from frappe.tests.classes.context_managers import set_user

        coding_type = self.make_type()
        method = "hamers_item_coding.specification_migration.preview"
        apply_method = "hamers_item_coding.specification_migration.apply"
        definitions = frappe.as_json([
            {
                "attribute_key": "size",
                "attribute_label": "Size",
                "meaning_key": "test_size",
                "value_kind": "Decimal",
                "unit": "mm",
                "required_value": 1,
                "native_attribute": "",
            }
        ])

        result = frappe.call(method, coding_type=coding_type.name, definitions=definitions, factors="{}")
        self.assertEqual(result["items"], 0)
        self.assertEqual(result["changes"], [])
        self.assertEqual(result["errors"], [])
        self.assertEqual(result["meaning_changes"], [])
        self.assertTrue(result["revision"])

        with set_user("Guest"), self.assertRaises(frappe.PermissionError):
            frappe.call(method, coding_type=coding_type.name, definitions=definitions, factors="{}")
        with set_user("Guest"), self.assertRaises(frappe.PermissionError):
            frappe.call(
                apply_method,
                coding_type=coding_type.name,
                definitions=definitions,
                factors="{}",
                revision=result["revision"],
            )

        self.assertEqual(
            frappe.utils.get_datetime(frappe.db.get_value(TYPE_DOCTYPE, coding_type.name, "modified")),
            frappe.utils.get_datetime(coding_type.modified),
        )
        self.assertEqual(frappe.db.count("Item", {TYPE_FIELD: coding_type.name}), 0)

    def test_stage1_data_import_rejects_conflicting_update(self):
        from hamers_item_coding.variant_creation import create_variant

        coding_type, template, attribute = self.make_variant_fixture()
        variant = create_variant(template.name, {attribute: "2"})
        variant.insert()
        original_counter = lock_series(coding_type.name)
        with TemporaryDirectory() as directory:
            path = Path(directory) / "variant.csv"
            with path.open("w", newline="", encoding="utf-8") as output:
                writer = csv.writer(output)
                writer.writerow(["name", "custom_hpi_specifications.name",
                                 "custom_hpi_specifications.attribute_key", "custom_hpi_specifications.attribute_value"])
                writer.writerow([variant.name, variant.get(VALUES_FIELD)[0].name, "size", "1"])
            data_import = frappe.get_doc(doctype="Data Import", reference_doctype="Item", import_type=UPDATE)
            importer = Importer("Item", data_import=data_import, file_path=str(path), console=True)
            with patch.dict(frappe.flags):
                importer.before_import()
                (payload,) = importer.import_file.get_payloads_for_import()
                with self.assertRaisesRegex(frappe.ValidationError, "conflicts with native"):
                    importer.process_doc(payload.doc)
        self.assertEqual(variant.reload().get(VALUES_FIELD)[0].attribute_value, "2")
        self.assertEqual(lock_series(coding_type.name), original_counter)

    def test_stage1_data_import_rejects_conflicting_insert(self):
        coding_type, template, attribute = self.make_variant_fixture()
        original_counter = lock_series(coding_type.name)
        with TemporaryDirectory() as directory:
            path = Path(directory) / "variant-insert.csv"
            with path.open("w", newline="", encoding="utf-8") as output:
                writer = csv.writer(output)
                writer.writerow(["item_name", "item_group", "stock_uom", "is_stock_item", "variant_of",
                                 "attributes.attribute", "attributes.attribute_value",
                                 "custom_hpi_specifications.attribute_key", "custom_hpi_specifications.attribute_value"])
                writer.writerow(["Imported variant", self.group, self.uom, "0", template.name, attribute, "2", "size", "1"])
            data_import = frappe.get_doc(doctype="Data Import", reference_doctype="Item", import_type=INSERT)
            importer = Importer("Item", data_import=data_import, file_path=str(path), console=True)
            with patch.dict(frappe.flags):
                importer.before_import()
                (payload,) = importer.import_file.get_payloads_for_import()
                with self.assertRaisesRegex(frappe.ValidationError, "conflicts with native"):
                    importer.process_doc(payload.doc)
        self.assertEqual(lock_series(coding_type.name), original_counter)
        self.assertFalse(frappe.db.exists("Item", {"item_name": "Imported variant"}))

    def test_stage2_native_value_change_updates_signatures(self):
        from erpnext.controllers.item_variant import create_variant
        from hamers_item_coding.setup import SIGNATURE_FIELD
        from hamers_item_coding.specifications import technical_signature
        from hamers_item_coding.variant_signatures import diagnostic

        coding_type, template, attribute = self.make_variant_fixture(mapped=False)
        shape = f"Stage2 Shape {self.prefix}"
        frappe.get_doc(doctype="Item Attribute", attribute_name=shape, item_attribute_values=[
            {"attribute_value": "Round", "abbr": f"r{self.prefix}"},
            {"attribute_value": "Square", "abbr": f"s{self.prefix}"},
        ]).insert()
        template.append("attributes", {"attribute": shape})
        template.save()
        variants = []
        for shape_value in ("Round", "Square"):
            variant = create_variant(template.name, {attribute: "2", shape: shape_value})
            variant.set(VALUES_FIELD, [{"attribute_key": "size", "attribute_value": "1"}])
            variant.insert()
            variants.append((variant, variant.item_name, variant.get(SIGNATURE_FIELD)))
        current = lock_series(coding_type.name)
        native = frappe.get_doc("Item Attribute", attribute)
        next(row for row in native.item_attribute_values if row.attribute_value == "2").attribute_value = "4"
        native.save()
        for variant, name, old_signature in variants:
            code = variant.name
            variant.reload()
            self.assertEqual(variant.attributes[0].attribute_value, "4")
            self.assertNotEqual(variant.get(SIGNATURE_FIELD), old_signature)
            self.assertEqual(variant.get(SIGNATURE_FIELD), technical_signature(variant, coding_type.name, variant.get(VALUES_FIELD)))
            self.assertEqual((variant.name, variant.item_name, lock_series(coding_type.name)), (code, name, current))
        self.assertFalse(diagnostic(attribute)["items"])

    def test_stage2_diagnostic_repairs_stale_signature(self):
        from erpnext.controllers.item_variant import create_variant
        from hamers_item_coding.setup import SIGNATURE_FIELD
        from hamers_item_coding.specifications import technical_signature
        from hamers_item_coding.variant_signatures import diagnostic, repair

        coding_type, template, attribute = self.make_variant_fixture(mapped=False)
        variant = create_variant(template.name, {attribute: "2"})
        variant.set(VALUES_FIELD, [{"attribute_key": "size", "attribute_value": "1"}])
        variant.insert()
        expected = technical_signature(variant, coding_type.name, variant.get(VALUES_FIELD))
        frappe.db.set_value("Item", variant.name, SIGNATURE_FIELD, "stale-stage2")
        variant.reload().save()
        self.assertEqual(variant.reload().get(SIGNATURE_FIELD), expected)
        frappe.db.set_value("Item", variant.name, SIGNATURE_FIELD, "stale-stage2")
        result = diagnostic(attribute)
        self.assertEqual([row["item"] for row in result["items"]], [variant.name])
        with self.assertRaisesRegex(frappe.ValidationError, "changed"):
            repair(attribute, "stale-revision")
        repair(attribute, result["revision"])
        self.assertEqual(variant.reload().get(SIGNATURE_FIELD), expected)
        self.assertFalse(diagnostic(attribute)["items"])

    def test_stage2_repair_refuses_signature_collision(self):
        from erpnext.controllers.item_variant import create_variant
        from hamers_item_coding.setup import SIGNATURE_FIELD
        from hamers_item_coding.specifications import technical_signature
        from hamers_item_coding.variant_signatures import diagnostic, repair

        coding_type, template, attribute = self.make_variant_fixture(mapped=False)
        variant = create_variant(template.name, {attribute: "2"})
        variant.set(VALUES_FIELD, [{"attribute_key": "size", "attribute_value": "1"}])
        variant.insert()
        expected = technical_signature(variant, coding_type.name, variant.get(VALUES_FIELD))
        other = self.make_item("3")
        frappe.db.set_value("Item", variant.name, SIGNATURE_FIELD, "stale-stage2")
        frappe.db.set_value("Item", other.name, SIGNATURE_FIELD, expected)
        result = diagnostic(attribute)
        self.assertTrue(any(row.get("duplicate_of") == other.name for row in result["conflicts"]))
        with self.assertRaisesRegex(frappe.ValidationError, "duplicate conflicts"):
            repair(attribute, result["revision"])
        self.assertEqual(variant.reload().get(SIGNATURE_FIELD), "stale-stage2")

    def test_stage2_limit_counts_variants_not_templates(self):
        from erpnext.controllers.item_variant import create_variant
        from hamers_item_coding.variant_signatures import diagnostic

        coding_type, template, attribute = self.make_variant_fixture(mapped=False)
        first = create_variant(template.name, {attribute: "1"})
        first.set(VALUES_FIELD, [{"attribute_key": "size", "attribute_value": "1"}])
        first.insert()
        with patch("hamers_item_coding.variant_signatures.MAX_VARIANTS", 1):
            self.assertFalse(diagnostic(attribute)["conflicts"])
            second = create_variant(template.name, {attribute: "2"})
            second.set(VALUES_FIELD, [{"attribute_key": "size", "attribute_value": "2"}])
            second.insert()
            with self.assertRaisesRegex(frappe.ValidationError, "More than 500 coded Variants"):
                diagnostic(attribute)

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

    def test_group_title_corrections_preserve_tree_codes_and_counters(self):
        from frappe.desk.treeview import get_children
        from frappe.tests.classes.context_managers import set_user

        from hamers_item_coding.group_titles import AUDIT_DOCTYPE, correct_title
        from hamers_item_coding.patches.v1_2.store_catalog_configuration import insert_baseline

        family_code = next(
            str(code) for code in range(997, 900, -1)
            if not frappe.db.exists("Item Group", {"name": ("like", f"{code} | %")})
        )
        self.prefix = family_code + "001"
        family = self.make_group(f"{family_code} | Sprint 2 family", get_root_of("Item Group"), is_group=1).name
        self.group = self.make_group(f"{self.prefix} | Sprint 2 leaf", family).name
        coding_type = self.make_type()
        item = self.make_item("2")
        old_leaf = self.group
        sibling_prefix = family_code + "002"
        sibling = self.make_group(f"{sibling_prefix} | Sibling leaf", family)
        before = {
            name: frappe.db.get_value("Item Group", name, ["lft", "rgt", "is_group", "parent_item_group"])
            for name in (family, old_leaf)
        }
        insert_baseline(self.prefix, expected_leaf=old_leaf, expected_parent=family, historical_floor=0)
        insert_baseline(sibling_prefix, expected_leaf=sibling.name, expected_parent=family, historical_floor=5)
        allocation = frappe.get_doc(ALLOCATION_DOCTYPE, item.name).as_dict()
        start = lock_series(self.prefix)
        manager = self.make_title_correction_user("System Manager", "Item Manager")
        with set_user(manager.name):
            new_family = correct_title(family, "Corrected family", "Confirmed family spelling")
            new_leaf = correct_title(old_leaf, "Corrected leaf", "Confirmed leaf spelling")
        self.group = new_leaf["item_group"]
        family_name = new_family["item_group"]
        self.assertEqual(family_name, f"{family_code} | Corrected family")
        self.assertEqual(self.group, self.prefix + " | Corrected leaf")

        for old, new, parent in ((family, family_name, before[family][3]), (old_leaf, self.group, family_name)):
            self.assertFalse(frappe.db.exists("Item Group", old))
            doc = frappe.get_doc("Item Group", new)
            self.assertEqual((doc.item_group_name, doc.lft, doc.rgt, doc.is_group, doc.parent_item_group),
                             (new, *before[old][:3], parent))
            self.assertIn(new, [row.title for row in get_children("Item Group", parent)])
        self.assertEqual(sibling.reload().parent_item_group, family_name)
        self.assertEqual(sibling.old_parent, family_name)
        self.assertEqual((coding_type.reload().item_group, coding_type.approved_parent_group), (self.group, family_name))
        baseline = frappe.get_doc(PREFIX_DOCTYPE, self.prefix)
        self.assertEqual((baseline.expected_leaf, baseline.expected_parent, baseline.historical_floor),
                         (self.group, family_name, 0))
        sibling_baseline = frappe.get_doc(PREFIX_DOCTYPE, sibling_prefix)
        self.assertEqual((sibling_baseline.expected_leaf, sibling_baseline.expected_parent, sibling_baseline.historical_floor),
                         (sibling.name, family_name, 5))
        self.assertEqual((item.reload().item_code, item.item_group), (item.name, self.group))
        self.assertEqual(frappe.get_doc(ALLOCATION_DOCTYPE, item.name).as_dict(), allocation)
        self.assertEqual(lock_series(self.prefix), start)
        self.assertEqual(self.make_item("3").name, self.prefix + f"{start + 1:04}")

        for correction, old, reason in (
            (new_family, family, "Confirmed family spelling"), (new_leaf, old_leaf, "Confirmed leaf spelling")
        ):
            audit = frappe.get_doc(AUDIT_DOCTYPE, correction["audit"])
            self.assertEqual((audit.old_name, audit.new_name, audit.actor, audit.reason),
                             (old, correction["item_group"], manager.name, reason))

    def make_title_correction_user(self, *roles):
        return frappe.get_doc(
            doctype="User", email=f"hpi-{frappe.generate_hash(length=10)}@example.com",
            first_name="HPI Test User", send_welcome_email=0, roles=[{"role": role} for role in roles],
        ).insert()

    def test_title_correction_rejects_denied_permissions_collision_and_structure(self):
        from frappe.tests.classes.context_managers import set_user

        from hamers_item_coding.group_titles import correct_title

        coding_type = self.make_type()
        family = coding_type.approved_parent_group
        for roles in (("Item Manager",), ("System Manager",)):
            with set_user(self.make_title_correction_user(*roles).name):
                with self.assertRaises(frappe.PermissionError):
                    correct_title(self.group, "Corrected", "Check permissions")

        target = self.make_group(self.prefix + " | Existing", family)
        with self.assertRaisesRegex(frappe.ValidationError, "already has that name or title"):
            correct_title(self.group, "Existing", "Check collision")
        with self.assertRaisesRegex(frappe.ValidationError, "numeric code is kept"):
            correct_title(self.group, "111111 | Renumbered", "Change identity")
        with self.assertRaises(TypeError):
            correct_title(self.group, "Corrected", "Attempt move", parent_item_group=target.name)

        group = frappe.get_doc("Item Group", self.group)
        for field, value in (("item_group_name", "Different title"), ("is_group", 1),
                             ("parent_item_group", get_root_of("Item Group"))):
            group.reload().set(field, value)
            with self.assertRaisesRegex(frappe.ValidationError, "requires a formal migration"):
                group.save()
        with self.assertRaisesRegex(frappe.ValidationError, "requires a formal migration"):
            frappe.rename_doc("Item Group", self.group, target.name, merge=True)
        self.assertTrue(frappe.db.exists("Item Group", self.group))

    def test_group_title_correction_rolls_back_after_native_rename(self):
        from hamers_item_coding.group_titles import AUDIT_DOCTYPE, correct_title
        from hamers_item_coding.patches.v1_2.store_catalog_configuration import insert_baseline

        coding_type = self.make_type()
        item = self.make_item()
        new_name = self.prefix + " | Simulated failure"
        insert_baseline(self.prefix, expected_leaf=self.group, expected_parent=coding_type.approved_parent_group)
        frappe.db.savepoint("failed_group_title")
        with patch(
            "hamers_item_coding.hamers_item_coding.doctype.hpi_group_title_correction."
            "hpi_group_title_correction.HPIGroupTitleCorrection.validate",
            side_effect=RuntimeError("Simulated audit failure"),
        ):
            with self.assertRaisesRegex(RuntimeError, "Simulated audit failure"):
                correct_title(self.group, "Simulated failure", "Check rollback")
            self.assertEqual(item.reload().item_group, new_name)
            self.assertEqual(frappe.db.get_value(PREFIX_DOCTYPE, self.prefix, "expected_leaf"), new_name)
        frappe.db.rollback(save_point="failed_group_title")

        self.assertFalse(frappe.db.exists("Item Group", new_name))
        self.assertFalse(frappe.db.exists(AUDIT_DOCTYPE, {"old_name": self.group}))
        self.assertEqual(item.reload().item_group, self.group)
        self.assertEqual(coding_type.reload().item_group, self.group)
        self.assertEqual(frappe.db.get_value(PREFIX_DOCTYPE, self.prefix, "expected_leaf"), self.group)
        self.assertEqual(lock_series(self.prefix), 1)
        with self.assertRaisesRegex(frappe.ValidationError, "requires a formal migration"):
            frappe.rename_doc("Item Group", self.group, new_name)

    def test_title_correction_preserves_reserved_and_issued_historical_replay(self):
        from hamers_item_coding.group_titles import correct_title
        from hamers_item_coding.historical_import import BATCH, ROW, apply, approve_reservation, preview
        from hamers_item_coding.series import reconcile_series

        self.make_type()
        self.make_item("10")
        reconcile_series(self.prefix, 5)
        batch = frappe.get_doc(doctype=BATCH, title="Staged reservation across title correction").insert()
        row = {
            "code": self.prefix + "0004", "item_group": self.group,
            "source_reference": self.prefix + "/title-correction/reserved",
            "item_name": "Archived title correction Item", "stock_uom": self.uom,
        }
        staged = frappe.get_doc(doctype=ROW, batch=batch.name, **row).insert()
        revision = preview(batch.name)["revision"]
        approve_reservation(batch.name, 1, revision, "Verified archive reservation")
        original = frappe.get_doc(ALLOCATION_DOCTYPE, row["code"]).as_dict()
        legacy_row = {**row, "code": self.prefix + "0006", "source_reference": self.prefix + "/title-correction/issued"}
        legacy = frappe.get_doc(doctype=BATCH, title="Archived JSON", records=frappe.as_json([legacy_row])).insert()
        self.assertEqual(apply(legacy.name, preview(legacy.name)["revision"])["rows"][0]["status"], "Imported")
        before_legacy = frappe.get_doc(ALLOCATION_DOCTYPE, legacy_row["code"]).as_dict()

        correct_title(self.group, "First correction", "Verified title")
        intermediate = self.prefix + " | First correction"
        new_name = correct_title(intermediate, "Final correction", "Verified second title")["item_group"]
        self.assertEqual(staged.reload().item_group, new_name)
        with self.assertRaisesRegex(frappe.ValidationError, "Preview it again"):
            apply(batch.name, revision)
        self.assertEqual(apply(batch.name, preview(batch.name)["revision"])["rows"][0]["status"], "Imported")
        self.assertEqual(apply(batch.name, preview(batch.name)["revision"])["rows"][0]["status"], "Already imported")
        reserved = frappe.get_doc(ALLOCATION_DOCTYPE, row["code"])
        self.assertEqual((reserved.state, reserved.item_group, reserved.payload_hash, reserved.evidence),
                         ("Issued", original.item_group, original.payload_hash, original.evidence))
        self.assertEqual(frappe.db.get_value("Item", row["code"], "item_group"), new_name)
        self.assertEqual(apply(legacy.name, preview(legacy.name)["revision"])["rows"][0]["status"], "Already imported")
        self.assertEqual(frappe.get_doc(ALLOCATION_DOCTYPE, legacy_row["code"]).as_dict(), before_legacy)
        legacy.reload()
        self.assertEqual(frappe.parse_json(legacy.records)[0], legacy_row)
        legacy.records = frappe.as_json([{**legacy_row, "item_name": "Changed archive content"}])
        legacy.save()
        self.assertEqual(preview(legacy.name)["rows"][0]["status"], "Rejected")

    def make_move_destination(self, across_families=False, specifications=None):
        source_prefix, source_group = self.prefix, self.group
        if across_families:
            family_code = next(
                str(code) for code in range(898, 850, -1)
                if not frappe.db.exists("Item Group", {"name": ("like", f"{code} | %")})
            )
            family = self.make_group(f"{family_code} | Move destination", get_root_of("Item Group"), is_group=1).name
        else:
            family_code = source_prefix[:3]
            family = frappe.db.get_value("Item Group", source_group, "parent_item_group")

        self.prefix = next(
            f"{family_code}{serial:03}" for serial in range(998, 1, -1)
            if not frappe.db.exists(TYPE_DOCTYPE, f"{family_code}{serial:03}")
            and not frappe.db.exists("Item Group", {"name": ("like", f"{family_code}{serial:03} | %")})
        )
        self.group = self.make_group(f"{self.prefix} | Move destination leaf", family).name
        try:
            destination = self.make_type()
            if specifications is not None:
                destination.set("specifications", specifications)
            destination.migration_status = "Complete"
            destination.save()
            return destination
        finally:
            self.prefix, self.group = source_prefix, source_group

    def test_move_within_family_preserves_old_issue_and_native_links(self):
        from frappe.tests.classes.context_managers import set_user

        from hamers_item_coding.item_move import confirm, preview
        from hamers_item_coding.move_dependencies import MOVE_DOCTYPE

        self.make_type()
        item = self.make_item("4")
        destination = self.make_move_destination()
        reserved = destination.name + "0001"
        insert_allocation(code=reserved, item_group=destination.item_group, state="Reserved")
        old_code, original_creation = item.name, item.reload().creation
        original_issue = frappe.get_doc(ALLOCATION_DOCTYPE, old_code).as_dict()
        comment = item.add_comment("Comment", "Preserve this Item reference")
        manager = self.make_title_correction_user("System Manager", "Item Manager")
        with set_user(manager.name):
            review = preview(old_code, destination.item_group)
            self.assertIn("Comment", review["dependencies"])
            self.assertNotIn("item_code", review)
            self.assertEqual(review["destination_family"], destination.approved_parent_group)
            self.assertEqual(lock_series(destination.name), 0)
            self.assertEqual(review["specifications"][0]["attribute_value"], "4")
            result = confirm(review["request_id"], frappe.as_json({"size": "4"}), "Correct classification", True)
            again = confirm(review["request_id"], {"size": "4"}, "Correct classification", True)
            self.assertTrue(again["replayed"])
            self.assertEqual(again["item_code"], result["item_code"])
            with self.assertRaisesRegex(frappe.ValidationError, "already been used"):
                confirm(review["request_id"], {"size": "4"}, "A different confirmation", True)

        new_code = destination.name + "0002"
        self.assertEqual(result["item_code"], new_code)
        self.assertFalse(frappe.db.exists("Item", old_code))
        renamed = frappe.get_doc("Item", new_code)
        self.assertEqual((renamed.creation, renamed.item_code, renamed.item_group, renamed.get(TYPE_FIELD)),
                         (original_creation, new_code, destination.item_group, destination.name))
        self.assertEqual(renamed.item_name, item.item_name)
        self.assertEqual(comment.reload().reference_name, new_code)
        self.assertEqual(frappe.get_doc(ALLOCATION_DOCTYPE, old_code).as_dict(), original_issue)
        self.assertEqual(frappe.db.get_value(ALLOCATION_DOCTYPE, new_code, "state"), "Issued")
        self.assertEqual(frappe.db.get_value(ALLOCATION_DOCTYPE, reserved, "state"), "Reserved")
        self.assertEqual(lock_series(self.prefix), 1)
        self.assertEqual(lock_series(destination.name), 2)
        audit = frappe.get_doc(MOVE_DOCTYPE, result["audit"])
        self.assertEqual((audit.old_code, audit.new_code, audit.actor, audit.reason),
                         (old_code, new_code, manager.name, "Correct classification"))
        with self.assertRaisesRegex(frappe.ValidationError, "cannot be renamed or merged"):
            frappe.rename_doc("Item", new_code, "GENERIC-RENAME")

        across = self.make_move_destination(across_families=True)
        second = preview(new_code, across.item_group)
        third_code = confirm(second["request_id"], {"size": "4"}, "Cross-family follow-up", True)["item_code"]
        self.assertEqual(audit.reload().item, third_code)
        self.assertEqual((audit.old_code, audit.new_code), (old_code, new_code))
        self.assertEqual(comment.reload().reference_name, third_code)

    def test_stage3_move_requires_explicit_meaning_and_audits_destination(self):
        from hamers_item_coding.item_move import confirm, preview
        from hamers_item_coding.move_dependencies import MOVE_DOCTYPE

        coding_type = self.make_type()
        coding_type.specifications[0].attribute_label = "Diameter"
        coding_type.save()
        item = self.make_item("8", is_purchase_item=1)
        destination = self.make_move_destination()
        destination.specifications[0].attribute_label = "Width"
        destination.specifications[0].meaning_key = "test_width"
        destination.save()
        review = preview(item.name, destination.item_group)
        self.assertEqual(review["source_specifications"][0]["attribute_value"], "8")
        self.assertEqual(review["source_specifications"][0]["attribute_label"], "Diameter")
        self.assertEqual(review["specifications"][0]["attribute_value"], "")
        with self.assertRaisesRegex(frappe.ValidationError, "every destination specification"):
            confirm(review["request_id"], {}, "Review width", True)
        self.assertEqual(lock_series(destination.name), 0)
        result = confirm(review["request_id"], {"size": "9"}, "Review width", True)
        moved = frappe.get_doc("Item", result["item"])
        self.assertEqual(moved.get(VALUES_FIELD)[0].attribute_value, "9")
        audit = frappe.get_doc(MOVE_DOCTYPE, result["audit"])
        self.assertEqual(frappe.parse_json(audit.source_specifications)[0]["attribute_value"], "8")
        self.assertEqual(frappe.parse_json(audit.destination_specifications)[0]["attribute_value"], "9")
        found = find_items(coding_type=destination.name, target="Material Request", material_request_type="Purchase",
                           specs=frappe.as_json([{"attribute_key": "size", "value": "9"}]))
        self.assertIn(moved.name, [row.name for row in found["items"]])

    def test_stage3_preview_carries_only_approved_compatible_meanings(self):
        from hamers_item_coding.item_move import preview

        self.make_type()
        item = self.make_item("8")
        cases = (
            ({"attribute_key": "size", "attribute_label": "Size", "value_kind": "Decimal", "unit": "mm"}, ""),
            ({"attribute_key": "width", "attribute_label": "Different label", "value_kind": "Decimal",
              "unit": "mm", "meaning_key": "test_size"}, "8"),
            ({"attribute_key": "size", "attribute_label": "Size", "value_kind": "Decimal",
              "unit": "cm", "meaning_key": "test_size"}, ""),
            ({"attribute_key": "size", "attribute_label": "Size", "value_kind": "Text",
              "unit": "mm", "meaning_key": "test_size"}, ""),
            ({"attribute_key": "size", "attribute_label": "Size", "value_kind": "Choice",
              "unit": "mm", "choices": "8\n9", "meaning_key": "test_size"}, ""),
        )
        for definition, expected in cases:
            destination = self.make_move_destination(specifications=[definition])
            review = preview(item.name, destination.item_group)
            self.assertEqual(review["specifications"][0]["attribute_value"], expected)
            self.assertEqual(review["source_specifications"][0]["attribute_value"], "8")
            self.assertEqual(lock_series(destination.name), 0)

    def test_stage3_choice_value_must_exist_in_destination_choices(self):
        from hamers_item_coding.item_move import preview

        coding_type = self.make_type()
        coding_type.specifications[0].value_kind = "Choice"
        coding_type.specifications[0].choices = "8\n9"
        coding_type.save()
        item = self.make_item("8")
        for choices, expected in (("9\n10", ""), ("8\n10", "8")):
            destination = self.make_move_destination(specifications=[{
                "attribute_key": "size", "attribute_label": "Size", "value_kind": "Choice",
                "unit": "mm", "choices": choices, "meaning_key": "test_size",
            }])
            self.assertEqual(preview(item.name, destination.item_group)["specifications"][0]["attribute_value"], expected)

    def test_stage3_source_meaning_change_invalidates_preview(self):
        from hamers_item_coding.item_move import confirm, preview
        from hamers_item_coding.specification_migration import apply as apply_specification, preview as preview_specification
        from hamers_item_coding.specifications import get_specifications

        coding_type = self.make_type()
        item = self.make_item("8")
        destination = self.make_move_destination()
        review = preview(item.name, destination.item_group)
        coding_type.reload()
        coding_type.specifications[0].meaning_key = "changed_meaning"
        with self.assertRaises(frappe.ValidationError):
            coding_type.save()
        definitions = get_specifications(coding_type.reload())
        definitions[0]["meaning_key"] = "changed_meaning"
        proposal = preview_specification(coding_type.name, definitions)
        self.assertEqual(proposal["meaning_changes"][0]["after"], "changed_meaning")
        apply_specification(coding_type.name, definitions, proposal["revision"])
        with self.assertRaisesRegex(frappe.ValidationError, "Preview the move again"):
            confirm(review["request_id"], {"size": "8"}, "Review source change", True)
        self.assertEqual(lock_series(destination.name), 0)

    def test_stage3_meaning_key_specification_import(self):
        from hamers_item_coding.specification_import import apply, preview

        coding_type = self.make_type()
        item = self.make_item("8")
        row = frappe.get_doc(doctype="HPI Specification Import", coding_type=coding_type.name,
                             operation="Change", attribute_key="size",
                             changes=frappe.as_json({"meaning_key": "approved_diameter"})).insert()
        report = preview(row.name)
        self.assertEqual(report["meaning_changes"], [{"key": "size", "before": "test_size", "after": "approved_diameter"}])
        self.assertEqual(apply(row.name, report["revision"])["status"], "Applied")
        self.assertEqual(coding_type.reload().specifications[0].meaning_key, "approved_diameter")
        self.assertEqual(item.reload().get(VALUES_FIELD)[0].attribute_value, "8")

    def test_move_across_families_requires_new_specs_and_rejects_duplicate(self):
        from hamers_item_coding.item_move import confirm, preview

        self.make_type()
        item = self.make_item("8")
        destination = self.make_move_destination(across_families=True, specifications=[{
            "attribute_key": "finish", "attribute_label": "Finish",
            "value_kind": "Choice", "required_value": 1, "choices": "Matte\nGloss",
        }])
        existing = self.make_item(
            item_group=destination.item_group,
            **{TYPE_FIELD: destination.name, VALUES_FIELD: [{"attribute_key": "finish", "attribute_value": "Matte"}]},
        )
        review = preview(item.name, destination.item_group)
        self.assertNotEqual(review["destination_family"], frappe.db.get_value("Item Group", self.group, "parent_item_group"))
        self.assertEqual(review["removed"], ["size"])
        self.assertEqual(review["specifications"][0]["attribute_value"], "")
        for values, message in (({"finish": ""}, "Enter a value"), ({"finish": "Matte"}, "same technical specifications")):
            with self.subTest(values=values), self.assertRaisesRegex(frappe.ValidationError, message):
                confirm(review["request_id"], values, "Move across families", True)
        self.assertEqual(lock_series(destination.name), 1)
        result = confirm(review["request_id"], {"finish": "Gloss"}, "Move across families", True)
        moved = frappe.get_doc("Item", result["item"])
        self.assertNotEqual(existing.name, moved.name)
        self.assertEqual(moved.name, destination.name + "0002")
        self.assertEqual([(row.attribute_key, row.attribute_value) for row in moved.get(VALUES_FIELD)], [("finish", "Gloss")])

    def test_move_rejects_stale_access_exhaustion_and_operational_dependencies(self):
        from frappe.tests.classes.context_managers import set_user

        from hamers_item_coding.item_move import confirm, preview
        from hamers_item_coding.series import reconcile_series

        self.make_type()
        item = self.make_item("9")
        destination = self.make_move_destination()
        for roles in (("Item Manager",), ("System Manager",)):
            with set_user(self.make_title_correction_user(*roles).name):
                with self.assertRaises(frappe.PermissionError):
                    preview(item.name, destination.item_group)
        first = preview(item.name, destination.item_group)
        item.description = "Edited after preview"
        item.save()
        with self.assertRaisesRegex(frappe.ValidationError, "Preview the move again"):
            confirm(first["request_id"], {"size": "9"}, "Stale request", True)

        second = preview(item.name, destination.item_group)
        rule = frappe.get_doc(doctype="Pricing Rule Detail", name=frappe.generate_hash(),
                              parent="Sprint 3 pricing dependency fixture", parenttype="Pricing Rule",
                              parentfield="items", item_code=item.name)
        rule.db_insert()
        with self.assertRaisesRegex(frappe.ValidationError, "Pricing Rule Detail"):
            confirm(second["request_id"], {"size": "9"}, "Dependent request", True)
        frappe.db.delete("Pricing Rule Detail", {"name": rule.name})
        bin_row = frappe.get_doc(doctype="Bin", name=frappe.generate_hash(), item_code=item.name, actual_qty=0)
        bin_row.db_insert()
        with self.assertRaisesRegex(frappe.ValidationError, "Bin"):
            preview(item.name, destination.item_group)
        frappe.db.delete("Bin", {"name": bin_row.name})
        for field, message in (("is_stock_item", "Only non-stock Items"), ("has_batch_no", "batch"),
                               ("has_variants", "Templates and variants")):
            frappe.db.set_value("Item", item.name, field, 1)
            with self.subTest(field=field), self.assertRaisesRegex(frappe.ValidationError, message):
                preview(item.name, destination.item_group)
            frappe.db.set_value("Item", item.name, field, 0)
        self.assertEqual(lock_series(destination.name), 0)
        reconcile_series(destination.name, 9999)
        with self.assertRaisesRegex(frappe.ValidationError, "no remaining Item Codes"):
            preview(item.name, destination.item_group)

    def test_move_blocks_erpnext_transactions_manufacturing_and_stock_before_allocation(self):
        from hamers_item_coding.item_move import preview

        self.make_type()
        item = self.make_item("10")
        destination = self.make_move_destination()
        destination_counter = lock_series(destination.name)
        references = (
            (
                "Purchase Order Item",
                {
                    "parent": "Sprint 4 purchase fixture",
                    "parenttype": "Purchase Order",
                    "parentfield": "items",
                    "item_code": item.name,
                    "qty": 1,
                    "rate": 1,
                    "uom": self.uom,
                    "stock_uom": self.uom,
                    "conversion_factor": 1,
                },
            ),
            (
                "Sales Order Item",
                {
                    "parent": "Sprint 4 sales fixture",
                    "parenttype": "Sales Order",
                    "parentfield": "items",
                    "item_code": item.name,
                    "qty": 1,
                    "rate": 1,
                    "uom": self.uom,
                    "stock_uom": self.uom,
                    "conversion_factor": 1,
                },
            ),
            (
                "BOM Item",
                {
                    "parent": "Sprint 4 BOM fixture",
                    "parenttype": "BOM",
                    "parentfield": "items",
                    "item_code": item.name,
                    "qty": 1,
                    "uom": self.uom,
                    "stock_uom": self.uom,
                    "conversion_factor": 1,
                },
            ),
            (
                "Work Order",
                {
                    "production_item": item.name,
                    "qty": 1,
                    "company": frappe.db.get_single_value("Global Defaults", "default_company"),
                    "planned_start_date": frappe.utils.today(),
                },
            ),
            (
                "Stock Ledger Entry",
                {
                    "item_code": item.name,
                    "warehouse": frappe.db.get_value("Warehouse", {}, "name"),
                    "company": frappe.db.get_value("Company", {}, "name"),
                    "posting_date": frappe.utils.today(),
                    "voucher_type": "Purchase Receipt",
                    "voucher_no": "Sprint 4 stock fixture",
                    "actual_qty": 0,
                    "qty_after_transaction": 0,
                    "valuation_rate": 0,
                    "stock_value": 0,
                    "stock_value_difference": 0,
                    "is_cancelled": "No",
                },
            ),
        )

        for doctype, fields in references:
            with self.subTest(doctype=doctype):
                reference = frappe.get_doc(doctype=doctype, **fields)
                reference.db_insert()
                with self.assertRaisesRegex(frappe.ValidationError, doctype):
                    preview(item.name, destination.item_group)
                self.assertEqual(lock_series(destination.name), destination_counter)
                frappe.db.delete(doctype, {"name": reference.name})

    def test_move_rolls_back_after_allocation_and_native_rename(self):
        from hamers_item_coding import item_move
        from hamers_item_coding.move_dependencies import MOVE_DOCTYPE

        self.make_type()
        item = self.make_item("10")
        destination = self.make_move_destination()
        old_code = item.name
        new_code = destination.name + "0001"
        native_rename = item_move.rename_doc

        def fail_after_rename(**kwargs):
            native_rename(**kwargs)
            raise RuntimeError("Simulated rename failure")

        from hamers_item_coding.hamers_item_coding.doctype.hpi_item_move.hpi_item_move import HPIItemMove

        for stage, failure in (
            ("allocated", patch.object(item_move, "rename_doc", side_effect=RuntimeError("Simulated failure"))),
            ("renamed", patch.object(item_move, "rename_doc", side_effect=fail_after_rename)),
            ("issued", patch.object(HPIItemMove, "validate", side_effect=RuntimeError("Simulated audit failure"))),
        ):
            review = item_move.preview(old_code, destination.item_group)
            frappe.db.savepoint("failed_item_move")
            with self.subTest(stage=stage), failure, self.assertRaisesRegex(RuntimeError, "Simulated"):
                item_move.confirm(review["request_id"], {"size": "10"}, "Check rollback", True)
            if stage == "issued":
                self.assertTrue(frappe.db.exists(ALLOCATION_DOCTYPE, new_code))
            self.assertEqual(lock_series(destination.name), 1)
            frappe.db.rollback(save_point="failed_item_move")
            self.assertFalse(frappe.db.exists("Item", new_code))
            self.assertFalse(frappe.db.exists(ALLOCATION_DOCTYPE, new_code))
            self.assertFalse(frappe.db.exists(MOVE_DOCTYPE, review["request_id"]))
            self.assertEqual(frappe.db.get_value("Item", old_code, "item_group"), self.group)
            self.assertEqual(lock_series(destination.name), 0)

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
        with self.assertRaises(frappe.ValidationError) as caught:
            self.make_item("+020")
        message = str(caught.exception)
        self.assertIn(first.item_code, message)
        self.assertIn(f"/desk/item/{first.name}", message)
        self.assertIn("Size: 20.00 mm", message)
        self.assertEqual(lock_series(self.prefix), current)
        self.assertNotEqual(self.make_item("25").name, first.name)

        other = self.make_item("30")
        with self.assertRaises(frappe.ValidationError) as caught:
            other.set(VALUES_FIELD, [{"attribute_key": "size", "attribute_value": "20"}])
            other.save()
        self.assertIn(first.item_code, str(caught.exception))
        self.assertEqual(other.reload().get(VALUES_FIELD)[0].attribute_value, "30")

    def test_duplicate_item_message_has_persian_translations(self):
        full_message = (
            "An Item with the same technical specifications already exists. "
            "Existing Item: {0}. Matching specifications: {1}"
        )
        full_translation = "کالایی با همین مشخصات فنی از قبل وجود دارد. کالای موجود: {0}. مشخصات منطبق: {1}"
        translations = Path(__file__).parent / "translations" / "fa.csv"
        with translations.open(encoding="utf-8", newline="") as source:
            entries = dict(csv.reader(source))
        self.assertEqual(entries["An Item with the same technical specifications already exists."],
                         "کالایی با همین مشخصات فنی از قبل وجود دارد.")
        self.assertEqual(entries[full_message], full_translation)
        self.assertEqual(frappe._(full_message, lang="fa"), full_translation)
        self.assertEqual(
            frappe._("An Item with the same technical specifications already exists.", lang="fa"),
            "کالایی با همین مشخصات فنی از قبل وجود دارد.",
        )
        self.assertEqual(entries["{0}: {1} {2}"], "{0}: {1} {2}")
        self.assertEqual(entries["No technical specifications"], "مشخصات فنی ثبت نشده است")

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
