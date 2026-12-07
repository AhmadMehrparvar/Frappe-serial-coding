frappe.ui.form.on("Item Group", {
    refresh(frm) {
        if (frm.is_new() || frm.is_dirty() || !frm.perm[0]?.write
            || !frappe.user.has_role("System Manager") || !/^[0-9]{3}(?:[0-9]{3})? \| /.test(frm.doc.name)) return;

        frm.add_custom_button(__("Correct Title"), () => {
            const item_group = frm.doc.name;
            const dialog = new frappe.ui.Dialog({
                title: __("Correct Item Group Title"),
                fields: [
                    { fieldname: "title", label: __("New Title"), fieldtype: "Data", reqd: 1 },
                    { fieldname: "reason", label: __("Reason"), fieldtype: "Small Text", reqd: 1 },
                ],
                primary_action_label: __("Apply"),
                async primary_action({ title, reason }) {
                    const { message } = await frappe.call({
                        method: "hamers_item_coding.group_titles.correct_title",
                        type: "POST",
                        args: { item_group, title, reason },
                        freeze: true,
                    });
                    dialog.hide();
                    frappe.model.remove_from_locals(frm.doctype, item_group);
                    frappe.set_route("Form", frm.doctype, message.item_group);
                },
            });
            dialog.show();
        });
    },
});
