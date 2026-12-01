import re

import frappe
from frappe import _
from frappe.model.naming import getseries

CODE = re.compile(r"[0-9]{10}")
MAX_SERIAL = 9999


def series_key(prefix):
    return f"HPI-ITEM-{prefix}"


def lock_series(prefix):
    series = frappe.qb.DocType("Series")
    rows = (
        frappe.qb.from_(series)
        .select(series.current)
        .where(series.name == series_key(prefix))
        .for_update()
        .run()
    )
    return rows[0][0] if rows else None


def highest_existing_serial(prefix):
    item = frappe.qb.DocType("Item")
    records = (
        frappe.qb.from_(item)
        .select(item.name, item.item_code)
        .where(item.name.like(f"{prefix}%") | item.item_code.like(f"{prefix}%"))
        .run()
    )
    return max(
        (
            int(code[6:])
            for record in records
            for code in record
            if code and code.startswith(prefix) and CODE.fullmatch(code)
        ),
        default=0,
    )


def initialize_series(prefix):
    # Provision the Series row when the type is created. First-use allocation
    # then locks an existing row, including when two Items arrive together.
    current = lock_series(prefix)
    highest = highest_existing_serial(prefix)
    series = frappe.qb.DocType("Series")
    key = series_key(prefix)
    if current is None:
        frappe.qb.into(series).columns(series.name, series.current).insert(key, highest).run()
    elif highest > current:
        frappe.qb.update(series).set(series.current, highest).where(series.name == key).run()


def reconcile_series(prefix, historical_serial):
    current = get_locked_current(prefix)
    highest = max(historical_serial, highest_existing_serial(prefix))
    if highest > current:
        series = frappe.qb.DocType("Series")
        frappe.qb.update(series).set(series.current, highest).where(series.name == series_key(prefix)).run()


def get_locked_current(prefix):
    current = lock_series(prefix)
    if current is None:
        frappe.throw(_("The item counter for prefix {0} has not been initialized.").format(prefix))
    return current


def allocate_code(prefix, minimum_current=0):
    current = get_locked_current(prefix)
    if current < minimum_current:
        frappe.throw(_("The counter for prefix {0} is below its approved historical serial.").format(prefix))
    while current < MAX_SERIAL:
        suffix = getseries(series_key(prefix), 4)
        code = prefix + suffix
        if not (frappe.db.exists("Item", code) or frappe.db.exists("Item", {"item_code": code})):
            return code
        current = int(suffix)
    frappe.throw(_("Item code capacity for prefix {0} has been exhausted (9999).").format(prefix))


def reserve_catalog_code(prefix, code):
    current = get_locked_current(prefix)
    if not isinstance(code, str) or not CODE.fullmatch(code) or code[:6] != prefix:
        frappe.throw(_("The catalog Item Code must be a ten-digit code for prefix {0}.").format(prefix))
    suffix = int(code[6:])
    if frappe.db.exists("Item", code) or frappe.db.exists("Item", {"item_code": code}):
        frappe.throw(_("Catalog Item Code {0} already exists.").format(code))
    if suffix <= current:
        frappe.throw(
            _("Catalog code {0} is below or equal to the last issued serial for this prefix.").format(code)
        )

    series = frappe.qb.DocType("Series")
    frappe.qb.update(series).set(series.current, suffix).where(series.name == series_key(prefix)).run()
    return code
