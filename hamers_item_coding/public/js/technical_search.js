(() => {
	const typeDoctype = "HPI Item Coding Type";
	const targets = ["Material Request", "BOM", "Work Order"];

	function openSearch(frm) {
		const dialog = new frappe.ui.Dialog({
			title: __("Find Items by Technical Specifications"),
			size: "large",
			fields: [
				{
					fieldname: "coding_type",
					label: __("Item Coding Type"),
					fieldtype: "Link",
					options: typeDoctype,
					reqd: 1,
					onchange: refreshOptions,
				},
				{
					fieldname: "warehouse",
					label: __("Warehouse"),
					fieldtype: "Link",
					options: "Warehouse",
					get_query: () => ({ filters: { company: frm.doc.company, is_group: 0, disabled: 0 } }),
				},
				{
					fieldname: "specifications",
					label: __("Technical Filters"),
					fieldtype: "Table",
					in_place_edit: true,
					data: [],
					fields: [
						{ fieldname: "attribute_key", label: __("Specification"), fieldtype: "Select", in_list_view: 1 },
						{ fieldname: "value", label: __("Value"), fieldtype: "Data", in_list_view: 1 },
					],
				},
				{ fieldname: "results", fieldtype: "HTML" },
			],
			primary_action_label: __("Search"),
			primary_action: runSearch,
		});
		let optionsVersion = 0;
		let searchVersion = 0;

		async function refreshOptions() {
			const version = ++optionsVersion;
			searchVersion++;
			const type = dialog.get_value("coding_type");
			const grid = dialog.fields_dict.specifications.grid;
			grid.df.data = [];
			grid.refresh();
			dialog.fields_dict.results.$wrapper.empty();
			const doc = type ? await frappe.db.get_doc(typeDoctype, type) : null;
			if (version !== optionsVersion) return;
			const options = (doc?.specifications || []).filter(row => !Number(row.retired)).map((row) => `${row.attribute_key} | ${row.attribute_label}`);
			grid.update_docfield_property("attribute_key", "options", ["", ...options].join("\n"));
		}

		async function runSearch(values) {
			const version = ++searchVersion;
			const specs = (values.specifications || [])
				.filter((row) => row.attribute_key || row.value)
				.map((row) => ({
					attribute_key: (row.attribute_key || "").split(" | ")[0],
					value: row.value || "",
				}));
			const result = await frappe.xcall("hamers_item_coding.search.find_items", {
				coding_type: values.coding_type,
				specs: JSON.stringify(specs),
				target: frm.doctype,
				company: frm.doc.company,
				warehouse: values.warehouse,
				document_name: frm.is_new() ? undefined : frm.doc.name,
				material_request_type: frm.doc.material_request_type,
				customer: frm.doc.customer,
			});
			if (version !== searchVersion) return;
			renderResults(dialog, frm, result);
		}

		dialog.show();
	}

	function renderResults(dialog, frm, result) {
		const wrapper = dialog.fields_dict.results.$wrapper.empty();
		if (!result.items.length) {
			$("<p>").text(__("No Items match these specifications.")).appendTo(wrapper);
			return;
		}
		const table = $('<table class="table table-bordered">').appendTo(wrapper);
		const header = $("<tr>").appendTo($("<thead>").appendTo(table));
		for (const label of ["Item Code", "Item Name", "On-hand Quantity", "Action"]) {
			$("<th>").text(__(label)).appendTo(header);
		}
		const body = $("<tbody>").appendTo(table);
		for (const item of result.items) {
			const row = $("<tr>").appendTo(body);
			$("<td>").text(item.name).appendTo(row);
			$("<td>").text(item.item_name).appendTo(row);
			const stock = item.on_hand === null ? "—" : `${item.on_hand} ${item.stock_uom}`;
			$("<td>").text(stock).appendTo(row);
			const button = $('<button type="button" class="btn btn-default btn-xs">')
				.text(__("Select"))
				.appendTo($("<td>").appendTo(row));
			button.on("click", async () => {
				button.prop("disabled", true);
				try {
					if (frm.doctype === "Work Order") {
						await frm.set_value("production_item", item.name);
					} else {
						const child = frm.add_child("items");
						await frappe.model.set_value(child.doctype, child.name, "item_code", item.name);
						frm.refresh_field("items");
					}
					dialog.hide();
				} finally {
					button.prop("disabled", false);
				}
			});
		}
		if (result.has_more) {
			$("<p>").text(__("More Items match. Add a filter to narrow your results.")).appendTo(wrapper);
		}
	}

	for (const doctype of targets) {
		frappe.ui.form.on(doctype, {
			refresh(frm) {
				if (frm.doc.docstatus === 0 && !frm.read_only &&
					frm.get_perm(0, frm.is_new() ? "create" : "write")) {
					frm.add_custom_button(__("Find Items by Specifications"), () => openSearch(frm));
				}
			},
		});
	}
})();
