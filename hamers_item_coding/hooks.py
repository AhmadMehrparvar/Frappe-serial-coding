app_name = "hamers_item_coding"
app_title = "Eiva Persian Frappe"
app_publisher = "Hamers Plasma"
app_description = "Ten-digit item coding and technical specifications"
app_email = ""
required_apps = ["erpnext"]

after_install = "hamers_item_coding.setup.sync_item_metadata"
after_migrate = "hamers_item_coding.setup.sync_item_metadata"

doctype_js = {
    "Item Group": "public/js/item_group.js",
    "Item": "public/js/item.js",
    "HPI Item Coding Type": "public/js/specification_migration.js",
    "HPI Historical Import": "public/js/historical_import.js",
    "HPI Specification Import": "public/js/specification_import.js",
    "HPI Catalog Baseline Import": "public/js/catalog_baseline_import.js",
}
app_include_js = ["/assets/hamers_item_coding/js/technical_search.js"]
override_whitelisted_methods = {
    "erpnext.controllers.item_variant.create_variant": "hamers_item_coding.variant_creation.create_variant",
    "erpnext.controllers.item_variant.enqueue_multiple_variant_creation": (
        "hamers_item_coding.variant_creation.enqueue_multiple_variant_creation"
    ),
}
extend_doctype_class = {"Item": ["hamers_item_coding.item.CodedItem"]}
doc_events = {
    "*": {
        event: "hamers_item_coding.move_dependencies.lock_referenced_items"
        for event in ("before_save", "before_submit", "before_update_after_submit", "before_cancel")
    },
    "Item": {
        "before_insert": "hamers_item_coding.item.prepare_insert",
        "before_validate": "hamers_item_coding.item.validate_item",
    },
    "Item Attribute": {"on_update": "hamers_item_coding.variant_signatures.on_attribute_update"},
    "Item Group": {
        "validate": "hamers_item_coding.catalog.protect_group_structure",
        "before_rename": "hamers_item_coding.catalog.protect_group_rename",
    },
    "Stock Settings": {"on_update": "hamers_item_coding.setup.sync_item_properties"},
}

after_sync = "hamers_item_coding.patches.v1_2.store_catalog_configuration.seed_prefix_baseline"
