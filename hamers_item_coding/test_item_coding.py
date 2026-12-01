import json
from pathlib import Path
from tempfile import TemporaryDirectory

import frappe
from frappe.tests.classes import IntegrationTestCase
from frappe.utils.nestedset import get_root_of

from hamers_item_coding.catalog import import_existing_catalog
from hamers_item_coding.search import find_items
from hamers_item_coding.series import lock_series
from hamers_item_coding.setup import TYPE_FIELD, VALUES_FIELD
from hamers_item_coding.specifications import TYPE_DOCTYPE


class TestItemCoding(IntegrationTestCase):
    def setUp(self):
        super().setUp()
        self.uom = frappe.db.get_value("UOM", {"enabled": 1}, "name")
        root = get_root_of("Item Group")
        self.assertTrue(root and self.uom, "Load ERPNext Item Groups and UOMs on the test site.")
        family = "039 | HPI test family"
        if not frappe.db.exists("Item Group", family):
            self.make_group(family, root, is_group=1)
        self.prefix = next(
            code for number in range(1, 1000) if not frappe.db.exists(TYPE_DOCTYPE, code := f"039{number:03}")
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

    def make_type(self):
        return frappe.get_doc(
            {
                "doctype": TYPE_DOCTYPE,
                "type_title": f"Test coding type {self.prefix}",
                "family_code": self.prefix[:3],
                "subfamily_code": self.prefix[3:],
                "item_group": self.group,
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
        self.make_type()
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
        self.make_type()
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
        self.assertEqual(self.make_item().name, self.prefix + "0043")
