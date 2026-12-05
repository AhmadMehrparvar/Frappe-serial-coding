(() => {
	const typeField = "custom_hpi_coding_type";
	const valuesField = "custom_hpi_specifications";
	const typeDoctype = "HPI Item Coding Type";

	function configureGrid(frm) {
		const grid = frm.get_field(valuesField).grid;
		grid.df.cannot_add_rows = true;
		grid.df.cannot_delete_rows = true;
		if (grid.docfields && grid.grid_rows) {
			grid.update_docfield_property("attribute_key", "read_only", 1);
		}
	}

	async function loadSpecifications(frm) {
		if (!frm.is_new()) return;
		const doc = frm.doc;
		const type = doc[typeField];
		const request = {};
		frm._hpiSpecificationRequest = request;
		const isCurrent = () =>
			frm._hpiSpecificationRequest === request &&
			frm.doc === doc &&
			frm.is_new() &&
			frm.doc[typeField] === type;
		if (!type) {
			frm._hpiSpecifications = { doc, type };
			frm.clear_table(valuesField);
			frm.refresh_field(valuesField);
			return;
		}

		const codingType = await frappe.db.get_doc(typeDoctype, type);
		if (!isCurrent()) return;
		if (doc.item_group !== codingType.item_group) {
			frm._hpiGroupFromType = codingType.item_group;
			try {
				await frm.set_value("item_group", codingType.item_group);
			} finally {
				frm._hpiGroupFromType = null;
			}
		}
		if (!isCurrent()) return;

		const previous = frm._hpiSpecifications;
		const keepValues = previous?.doc !== doc || previous.type === type;
		const rows = keepValues ? doc[valuesField] || [] : [];
		const byKey = new Map(rows.map((row) => [row.attribute_key, row.attribute_value]));
		frm._hpiSpecifications = { doc, type };
		frm.clear_table(valuesField);

		for (const definition of (codingType.specifications || []).filter(row => !Number(row.retired))) {
			frm.add_child(valuesField, {
				attribute_key: definition.attribute_key,
				attribute_label: definition.attribute_label,
				attribute_value: byKey.get(definition.attribute_key) ?? "",
				value_kind: definition.value_kind,
				unit: definition.unit,
				required_value: definition.required_value,
				choices: definition.choices,
			});
		}
		frm.refresh_field(valuesField);
		configureGrid(frm);
	}

	async function selectTypeFromGroup(frm) {
		const doc = frm.doc;
		const group = doc.item_group;
		const type = doc[typeField];
		if (!frm.is_new() || frm._hpiGroupFromType === group) return;
		let nextType = null;
		if (group) {
			const { message } = await frappe.db.get_value(
				typeDoctype,
				{ item_group: group, disabled: 0 },
				"name"
			);
			nextType = message?.name ?? null;
		}
		if (frm.doc === doc && frm.is_new() && doc.item_group === group && doc[typeField] === type && type !== nextType) {
			await frm.set_value(typeField, nextType);
		}
	}

	frappe.ui.form.on("Item", {
		setup(frm) {
			frm.set_query(typeField, () => ({ filters: { disabled: 0 } }));
		},
		async refresh(frm) {
			frm.toggle_reqd("item_code", false);
			frm.toggle_enable("item_code", !frm.is_new() && !frm.doc[typeField]);
			if (frm.doc[typeField]) frm.toggle_display("item_code", true);
			frm.toggle_reqd(typeField, frm.is_new());
			frm.toggle_enable(typeField, frm.is_new());
			frm.toggle_enable("item_group", frm.is_new() || !frm.doc[typeField]);
			if (!frm.is_new()) {
				configureGrid(frm);
				return;
			}

			frm.toggle_display("naming_series", false);
			if (frm.doc.variant_of && !frm.doc[typeField]) {
				const doc = frm.doc;
				const { message } = await frappe.db.get_value("Item", doc.variant_of, typeField);
				if (frm.doc !== doc || !frm.is_new() || frm.doc[typeField]) return;
				if (message?.[typeField]) {
					await frm.set_value(typeField, message[typeField]);
					return;
				}
			}
			if (!frm.doc[typeField] && frm.doc.item_group) {
				await selectTypeFromGroup(frm);
				if (frm.doc[typeField]) return;
			}
			await loadSpecifications(frm);
		},
		[typeField]: loadSpecifications,
		item_group: selectTypeFromGroup,
	});

	frappe.ui.form.on("HPI Item Specification Value", {
		choose_value(frm, cdt, cdn) {
			const row = locals[cdt][cdn];
			frappe.prompt(
				{
					fieldname: "choice",
					label: row.attribute_label,
					fieldtype: "Select",
					options: "\n" + row.choices,
					default: row.attribute_value,
					reqd: 1,
				},
				({ choice }) => frappe.model.set_value(cdt, cdn, "attribute_value", choice)
			);
		},
	});
})();
