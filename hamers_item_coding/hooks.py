app_name = "hamers_item_coding"
app_title = "Hamers Item Coding"
app_publisher = "Hamers Plasma"
app_description = "Ten-digit item coding and technical specifications"
app_email = ""
required_apps = ["erpnext"]

after_install = "hamers_item_coding.setup.sync_item_metadata"
after_migrate = "hamers_item_coding.setup.sync_item_metadata"

doctype_js = {"Item": "public/js/item.js"}
app_include_js = ["/assets/hamers_item_coding/js/technical_search.js"]
extend_doctype_class = {"Item": ["hamers_item_coding.item.CodedItem"]}
doc_events = {
    "Item": {
        "before_insert": "hamers_item_coding.item.prepare_insert",
        "before_validate": "hamers_item_coding.item.validate_item",
    },
    "Stock Settings": {"on_update": "hamers_item_coding.setup.sync_item_properties"},
}
