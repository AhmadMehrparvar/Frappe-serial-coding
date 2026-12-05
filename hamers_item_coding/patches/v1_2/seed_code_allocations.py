import frappe

from hamers_item_coding.allocation import DOCTYPE, record_issue
from hamers_item_coding.series import CODE
from hamers_item_coding.setup import TYPE_FIELD
from hamers_item_coding.specifications import TYPE_DOCTYPE


def execute():
    cursor = ""
    while rows := frappe.get_all(
        "Item", filters={"name": [">", cursor], TYPE_FIELD: ["is", "set"]},
        fields=["name", "item_code", "item_group", TYPE_FIELD], order_by="name", limit=500,
    ):
        for row in rows:
            prefix = row[TYPE_FIELD]
            if (
                row.name == row.item_code and CODE.fullmatch(row.name)
                and row.name[:6] == prefix and row.name[6:] != "0000"
                and row.item_group == frappe.db.get_value(TYPE_DOCTYPE, prefix, "item_group")
                and not frappe.db.exists(DOCTYPE, row.name)
            ):
                record_issue(row.name, row.item_group)
        cursor = rows[-1].name
