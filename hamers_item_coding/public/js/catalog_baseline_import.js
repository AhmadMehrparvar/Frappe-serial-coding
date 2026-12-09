frappe.ui.form.on("HPI Catalog Baseline Import", {
    refresh(frm) {
        if (frm.is_new() || frm.is_dirty() || frm.doc.status === "Applied" || !frappe.user.has_role("System Manager")) return;
        const endpoint = "hamers_item_coding.catalog_baseline_import.";
        frm.add_custom_button(__("Preview Baseline"), async () => {
            const {message} = await frappe.call({method: endpoint + "preview", args: {name: frm.doc.name}, freeze: true});
            const dialog = new frappe.ui.Dialog({title: __("Review Catalog Baseline"), fields: [{fieldname: "report", fieldtype: "HTML"}]});
            $("<pre>").text(JSON.stringify(message, null, 2)).appendTo(dialog.fields_dict.report.$wrapper);
            if (message.revision) dialog.set_primary_action(__("Apply Reviewed Baseline"), async () => {
                if (frm.is_dirty()) return;
                const {message: result} = await frappe.call({method: endpoint + "apply", args: {name: frm.doc.name, revision: message.revision}, freeze: true});
                dialog.hide();
                frappe.msgprint({message: frappe.utils.escape_html(result.result)});
                frm.reload_doc();
            });
            dialog.show();
        });
    },
});
