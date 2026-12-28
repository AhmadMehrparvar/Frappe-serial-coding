frappe.ui.form.on("Eiva CFO Reporting Settings", {
    refresh(frm) {
        if (frm.perm[0]?.write) {
            frm.add_custom_button(__("Suggest Account Levels"), () => eiva_suggest_account_levels(frm));
        }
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

function eiva_suggest_account_levels(frm) {
    const dialog = new frappe.ui.Dialog({
        title: __("Suggest Account Levels"),
        fields: [
            {fieldname: "company", label: __("Company"), fieldtype: "Link", options: "Company", reqd: 1},
            {fieldname: "info", fieldtype: "HTML", options: `<p>${__("Review and select the rows to add. Blank levels require manual selection. Existing mappings will be preserved. Save the settings to approve your changes.")}</p>`},
            {fieldname: "accounts", label: __("Account Levels for Review"), fieldtype: "Table", cannot_add_rows: true,
                in_place_edit: true, fields: [
                    {fieldname: "account", label: __("Account"), fieldtype: "Link", options: "Account", read_only: 1, in_list_view: 1},
                    {fieldname: "account_number", label: __("Account Number"), fieldtype: "Data", read_only: 1, in_list_view: 1},
                    {fieldname: "account_level", label: __("Account Level"), fieldtype: "Select", options: "\ngroup\ngeneral\nsubsidiary\nfixed_detail_1\nfixed_detail_2", in_list_view: 1},
                ]},
        ],
        primary_action_label: __("Add Reviewed Levels"),
        primary_action(values) {
            const existing = new Set((frm.doc.account_levels || []).map((row) => row.account));
            let added = 0;
            const selected = dialog.fields_dict.accounts.grid.get_selected_children();
            if (!selected.length) { frappe.msgprint(__("Select at least one account row.")); return; }
            if (selected.some((row) => !row.account_level)) { frappe.msgprint(__("Select an account level for each selected row.")); return; }
            for (const row of selected) {
                if (!row.account_level || existing.has(row.account)) continue;
                const target = frm.add_child("account_levels");
                target.account = row.account;
                target.account_level = row.account_level;
                existing.add(row.account);
                added++;
            }
            frm.refresh_field("account_levels");
            if (added) frm.dirty();
            frappe.show_alert({message: __("{0} account levels added. Save to approve.", [added]), indicator: "blue"});
            dialog.hide();
        },
    });
    const company = dialog.get_field("company");
    let requestId = 0;
    company.df.change = async () => {
        const selected = company.get_value();
        const currentRequest = ++requestId;
        dialog.fields_dict.accounts.df.data = [];
        dialog.fields_dict.accounts.grid.refresh();
        dialog.disable_primary_action();
        if (!selected) return;
        try {
            const {message} = await frappe.call({
                method: "hamers_item_coding.eiva_cfo_reporting.account_level_suggestions.suggest_account_levels",
                type: "GET", args: {company: selected},
            });
            if (requestId !== currentRequest || company.get_value() !== selected) return;
            const existing = new Set((frm.doc.account_levels || []).map((row) => row.account));
            dialog.fields_dict.accounts.df.data = (message || []).filter((row) => !existing.has(row.account));
            dialog.fields_dict.accounts.grid.refresh();
        } finally {
            if (requestId === currentRequest) dialog.enable_primary_action();
        }
    };
    dialog.show();
}
