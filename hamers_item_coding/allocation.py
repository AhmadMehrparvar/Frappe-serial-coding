import frappe
from frappe import _

DOCTYPE = "HPI Code Allocation"


def insert_allocation(**fields):
    allocation = frappe.get_doc(doctype=DOCTYPE, **fields)
    allocation.flags.hpi_internal_allocation = True
    allocation.insert(ignore_permissions=True)


def record_issue(code, item_group, historical=None):
    if historical:
        reservation = frappe.db.get_value(
            DOCTYPE, code, ["state", "source_id", "item_group", "payload_hash"], as_dict=True, for_update=True
        )
        if reservation:
            if (reservation.state, reservation.source_id, reservation.item_group, reservation.payload_hash) != (
                "Reserved", historical["source_id"], historical["item_group"], historical["payload_hash"]
            ):
                frappe.throw(_("This code already has a different allocation."))
            frappe.db.set_value(DOCTYPE, code, "state", "Issued")
            return
    evidence = {"item_group": item_group, **(historical or {})}
    insert_allocation(code=code, state="Issued", **evidence)
