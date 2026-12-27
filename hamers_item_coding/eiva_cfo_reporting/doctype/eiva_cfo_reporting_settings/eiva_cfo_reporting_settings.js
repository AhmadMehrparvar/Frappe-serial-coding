frappe.ui.form.on("Eiva CFO Reporting Settings", {
    refresh(frm) {
        frm.page.set_title(__("Financial Reporting Settings"));
        frm.set_df_property("enabled", "label", __("Enable Financial Reporting"));
        if (frappe.boot.lang === "fa") {
            frm.page.wrapper.attr("dir", "rtl").css("text-align", "right");
        }
    },
});

frappe.ui.form.on("Eiva CFO Voucher Category", {
    voucher_type(frm, cdt, cdn) {
        frappe.model.set_value(cdt, cdn, "voucher_subtype", "");
        eiva_update_subtypes(frm, cdt, cdn);
    },
    form_render(frm, cdt, cdn) {
        eiva_update_subtypes(frm, cdt, cdn);
    },
});

async function eiva_update_subtypes(frm, cdt, cdn) {
    const row = locals[cdt][cdn];
    const grid_row = frm.fields_dict.voucher_categories.grid.grid_rows_by_docname[cdn];
    if (!row.voucher_type || !grid_row) return;
    const { message } = await frappe.call({
        method: "hamers_item_coding.eiva_cfo_reporting.options.voucher_subtypes",
        type: "GET",
        args: { voucher_type: row.voucher_type },
    });
    const control = grid_row.grid_form?.fields_dict.voucher_subtype || grid_row.columns?.voucher_subtype?.field;
    if (control) control.set_data(message || []);
}
