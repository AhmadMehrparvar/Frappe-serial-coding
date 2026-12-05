frappe.ui.form.on("HPI Specification Import", {
    refresh(frm) {
        if (frm.is_new() || frm.is_dirty() || frm.doc.status === "Applied"
            || !frappe.user.has_role("System Manager")) return;
        const endpoint = "hamers_item_coding.specification_import.";
        const request = async (method, args = {}) => (await frappe.call({
            method: endpoint + method,
            args: {name: frm.doc.name, ...args},
            freeze: true,
        })).message;
        frm.add_custom_button(__("Preview Specification Import"), async () => {
            const report = await request("preview");
            const dialog = new frappe.ui.Dialog({
                title: __("Specification Import Preview"),
                size: "large",
                fields: [{fieldname: "report", fieldtype: "HTML"}],
            });
            $("<pre>").css({"max-height": "24rem", overflow: "auto"})
                .text(JSON.stringify(report, null, 2)).appendTo(dialog.fields_dict.report.$wrapper);
            if (report.revision) {
                dialog.set_primary_action(__("Apply Previewed Row"), async () => {
                    if (frm.is_dirty()) return;
                    const result = await request("apply", {revision: report.revision});
                    dialog.hide();
                    frappe.msgprint({message: frappe.utils.escape_html(result.result)});
                    frm.reload_doc();
                });
            }
            dialog.show();
        });
    },
});
