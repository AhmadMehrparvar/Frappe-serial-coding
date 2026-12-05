frappe.ui.form.on("HPI Item Coding Type", {
    refresh(frm) {
        if (frm.is_new() || !frappe.user.has_role("System Manager")) return;
        frm.add_custom_button(__("Synchronize Item Specifications"), () => {
            const keys = ["attribute_key", "attribute_label", "value_kind", "unit", "required_value", "choices"];
            const definitions = (frm.doc.specifications || []).map(
                row => Object.fromEntries(keys.map(key => [key, row[key]]))
            );
            const endpoint = "hamers_item_coding.specification_migration.";
            const dialog = new frappe.ui.Dialog({
                title: __("Synchronize Item Specifications"),
                size: "extra-large",
                fields: [
                    {fieldname: "definitions", label: __("Proposed Definitions"), fieldtype: "Code",
                        options: "JSON", reqd: 1, default: JSON.stringify(definitions, null, 2)},
                    {fieldname: "factors", label: __("Conversion Factors by Key"), fieldtype: "Code",
                        options: "JSON", default: "{}",
                        description: __("For example, enter 0.1 for a length key when changing millimetres to centimetres.")},
                    {fieldname: "report", fieldtype: "HTML"},
                ],
            });
            async function preview() {
                const args = dialog.get_values();
                if (!args) return;
                const {message} = await frappe.call({method: endpoint + "preview", args, freeze: true});
                const wrapper = dialog.fields_dict.report.$wrapper.empty();
                $("<pre>").css({"max-height": "24rem", overflow: "auto"})
                    .text(JSON.stringify({
                        [__("Affected Items")]: message.items,
                        [__("Changes")]: message.changes,
                        [__("Missing Required Values")]: message.incomplete,
                        [__("Blocking Errors")]: message.errors,
                    }, null, 2)).appendTo(wrapper);
                if (message.errors.length) return;
                dialog.set_primary_action(__("Apply Previewed Changes"), async () => {
                    const current = dialog.get_values();
                    if (!current || current.definitions !== args.definitions || current.factors !== args.factors) {
                        dialog.set_primary_action(__("Preview"), preview);
                        return;
                    }
                    await frappe.call({
                        method: endpoint + "apply",
                        args: {...args, revision: message.revision},
                        freeze: true,
                    });
                    dialog.hide();
                    frm.reload_doc();
                });
            }
            dialog.set_secondary_action(preview);
            dialog.set_secondary_action_label(__("Preview Again"));
            dialog.set_primary_action(__("Preview"), preview);
            dialog.show();
        });
    },
});
