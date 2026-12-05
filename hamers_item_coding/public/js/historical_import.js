frappe.ui.form.on("HPI Historical Import", {
    refresh(frm) {
        if (frm.is_new() || frm.is_dirty() || !frappe.user.has_role("System Manager")) return;
        if (!(frm.doc.records || "").trim()) {
            frm.add_custom_button(__("View Staged Rows"), () => {
                frappe.set_route("List", "HPI Historical Import Row", {batch: frm.doc.name});
            });
            frm.add_custom_button(__("Import Staging CSV"), () => {
                frappe.new_doc("Data Import", {
                    reference_doctype: "HPI Historical Import Row",
                    import_type: "Insert New Records",
                });
            });
        }
        const endpoint = "hamers_item_coding.historical_import.";
        const request = async (method, args = {}) => (await frappe.call({
            method: endpoint + method,
            args: {batch: frm.doc.name, ...args},
            freeze: true,
        })).message;
        frm.add_custom_button(__("Preview Historical Import"), async () => {
            const result = await request("preview");
            const dialog = new frappe.ui.Dialog({
                title: __("Historical Import Preview"),
                size: "large",
                fields: [{fieldname: "rows", fieldtype: "HTML"}],
                primary_action_label: __("Apply Ready Rows"),
                async primary_action() {
                    if (frm.is_dirty()) return;
                    await request("apply", {revision: result.revision});
                    dialog.hide();
                    frm.reload_doc();
                },
            });
            $("<pre>").css({"max-height": "24rem", overflow: "auto"})
                .text(JSON.stringify(result.rows, null, 2)).appendTo(dialog.fields_dict.rows.$wrapper);
            if (result.rows.some(row => row.status === "Needs evidence")) {
                dialog.set_secondary_action_label(__("Record Verified Evidence"));
                dialog.set_secondary_action(() => frappe.prompt([
                    {fieldname: "row_number", label: __("Row Number"), fieldtype: "Int", reqd: 1},
                    {fieldname: "evidence", label: __("Verified Source Evidence"), fieldtype: "Small Text", reqd: 1},
                ], async values => {
                    await request("approve_reservation", {...values, revision: result.revision});
                    dialog.hide();
                    frappe.show_alert(__("Reservation saved. Preview the batch again."));
                }, __("Reserve Historical Code"), __("Reserve")));
            }
            dialog.show();
        });
    },
});
