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

(() => {
	const endpoint = "hamers_item_coding.item_move.";

	async function call(method, args) {
		const { message } = await frappe.call({ method: endpoint + method, args, freeze: true });
		return message;
	}

	function show_review(frm, review) {
		const specification_fields = review.specifications.map((spec, index) => ({
			fieldname: "spec_" + index,
			fieldtype: spec.value_kind === "Choice" ? "Select" : "Data",
			label: spec.attribute_label + (spec.unit ? " (" + spec.unit + ")" : ""),
			reqd: Number(spec.required_value),
			default: spec.attribute_value,
			options: spec.value_kind === "Choice" ? ["", ...(spec.choices || "").split("\n")] : undefined,
			description: spec.change === "retained" ? __("Carried from the current Item") : __("Review for the destination"),
		}));

		const dialog = new frappe.ui.Dialog({
			title: __("Review Item Move"),
			size: "large",
			fields: [
				{ fieldname: "summary", fieldtype: "HTML" },
				...specification_fields,
				{ fieldname: "reason", label: __("Reason"), fieldtype: "Small Text", reqd: 1 },
				{
					fieldname: "dependencies_reviewed", fieldtype: "Check", reqd: 1,
					label: __("I reviewed all destination specification values and external references, and paused integrations that write this Item Code"),
				},
			],
			primary_action_label: __("Move Item"),
			async primary_action(form) {
				if (!form.dependencies_reviewed) {
					frappe.msgprint(__("Confirm that you reviewed external references."));
					return;
				}
				const values = Object.fromEntries(review.specifications.map((spec, index) => [
					spec.attribute_key, form["spec_" + index] || "",
				]));
				const result = await call("confirm", {
					request_id: review.request_id, values, reason: form.reason, dependencies_reviewed: true,
				});
				dialog.hide();
				frappe.model.remove_from_locals(frm.doctype, review.source);
				frappe.set_route("Form", frm.doctype, result.item);
				frappe.show_alert({ message: __("Issued Item Code {0}", [result.item_code]), indicator: "green" });
			},
		});
		const summary = dialog.fields_dict.summary.$wrapper;
		$("<strong>").text(__("Current Item specifications")).appendTo(summary);
		const source_specs = $("<ul>").appendTo(summary);
		for (const spec of review.source_specifications) {
			$("<li>").text(`${spec.attribute_label}: ${spec.attribute_value || ""}${spec.unit ? " " + spec.unit : ""}`).appendTo(source_specs);
		}
		for (const [label, value] of [
			[__("Destination family"), review.destination_family],
			[__("Destination leaf"), review.destination_group],
			[__("Approved prefix"), review.prefix],
			[__("Specifications removed from the Item"), review.removed.join(", ") || __("None")],
			[__("Live administrative references"), review.dependencies.join(", ") || __("None")],
		]) {
			const line = $("<p>").appendTo(summary);
			$("<strong>").text(label + " ").appendTo(line);
			line.append(document.createTextNode(value));
		}
		const defaults = $("<details>").appendTo(summary);
		$("<summary>").text(__("Review defaults and taxes")).appendTo(defaults);
		$("<p>").text(__("Item defaults are kept. ERPNext can fill defaults from the destination when the Item has none.")).appendTo(defaults);
		for (const [key, title] of [
			["item", __("Current Item defaults")], ["source_group", __("Source group defaults")],
			["destination_group", __("Destination group defaults")], ["item_taxes", __("Current Item taxes")],
			["source_taxes", __("Source group taxes")], ["destination_taxes", __("Destination group taxes")],
		]) {
			$("<strong>").text(title).appendTo(defaults);
			const detail = $("<ul>").appendTo(defaults);
			for (const row of review.defaults[key]) {
				const fields = Object.entries(row).filter(([, value]) => value !== null && value !== "");
				$("<li>").text(fields.map(([field, value]) => __(frappe.model.unscrub(field)) + ": " + value).join(", ")).appendTo(detail);
			}
			if (!review.defaults[key].length) $("<li>").text(__("None")).appendTo(detail);
		}
		dialog.show();
	}

	frappe.ui.form.on("Item", {
		refresh(frm) {
			if (frm.is_new() || frm.is_dirty() || !frm.perm[0]?.write || !frm.doc.custom_hpi_coding_type
				|| !frappe.user.has_role("System Manager")) return;
			frm.add_custom_button(__("Move to Item Group"), () => {
				const dialog = new frappe.ui.Dialog({
					title: __("Move to Item Group"),
					fields: [{
						fieldname: "destination_group", label: __("Destination Item Group"), fieldtype: "Link",
						options: "Item Group", reqd: 1,
						get_query: () => ({ filters: { is_group: 0, name: ["!=", frm.doc.item_group] } }),
					}],
					primary_action_label: __("Preview Move"),
					async primary_action({ destination_group }) {
						const review = await call("preview", { item_code: frm.doc.name, destination_group });
						dialog.hide();
						show_review(frm, review);
					},
				});
				dialog.show();
			});
		},
	});
})();
