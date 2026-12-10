frappe.ui.form.on("HPI Item Coding Type", {
    refresh(frm) {
        if (frm.is_new() || !frappe.user.has_role("System Manager")) return;
        frm.add_custom_button(__("Resolve Variant Specification"), () => {
            const dialog = new frappe.ui.Dialog({
                title: __("Resolve Variant Specification"),
                fields: [
                    {fieldname: "item_code", label: __("Item Variant"), fieldtype: "Link", options: "Item", reqd: 1},
                    {fieldname: "specification_key", label: __("Specification Key"), fieldtype: "Data", reqd: 1},
                    {fieldname: "native_attribute", label: __("Native Item Attribute"), fieldtype: "Link", options: "Item Attribute", reqd: 1},
                    {fieldname: "expected_value", label: __("Reviewed Specification Value"), fieldtype: "Data"},
                    {fieldname: "expected_native_value", label: __("Reviewed Native Value"), fieldtype: "Data", reqd: 1},
                    {fieldname: "reason", label: __("Reason"), fieldtype: "Small Text", reqd: 1},
                ],
                primary_action_label: __("Set Specification to Native Value"),
                async primary_action(values) {
                    values.expected_value = values.expected_value || "";
                    await frappe.call({method: "hamers_item_coding.variant_resolution.resolve", args: values, freeze: true});
                    dialog.hide();
                    frappe.msgprint(__("Specification updated. Preview the mapping again."));
                },
            });
            dialog.show();
        });
        frm.add_custom_button(__("Synchronize Item Specifications"), () => {
            const keys = ["attribute_key", "attribute_label", "value_kind", "unit", "required_value", "choices", "native_attribute", "meaning_key"];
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
                const values = dialog.get_values();
                if (!values) return;
                const args = {...values, coding_type: frm.doc.name};
                const {message} = await frappe.call({method: endpoint + "preview", args, freeze: true});
                const wrapper = dialog.fields_dict.report.$wrapper.empty();
                $("<pre>").css({"max-height": "24rem", overflow: "auto"})
                    .text(JSON.stringify({
                        [__("Affected Items")]: message.items,
                        [__("Changes")]: message.changes,
                        [__("Meaning changes")]: message.meaning_changes,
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
