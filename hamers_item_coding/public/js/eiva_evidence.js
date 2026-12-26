frappe.provide("eiva.finance");

eiva.finance.evidence = (report, account) => {
    const dialog = new frappe.ui.Dialog({
        title: __("Posting Evidence"), size: "extra-large",
        fields: [
            { fieldname: "segment", fieldtype: "Select", label: __("Posting Window"), options: [
                { label: __("Opening"), value: "opening" },
                { label: __("Period"), value: "period" },
            ], default: "period" },
            { fieldname: "evidence", fieldtype: "HTML" },
        ],
    });
    const filters = JSON.stringify(report.get_filter_values());
    const load = async (offset) => {
        const segment = dialog.get_value("segment");
        const { message } = await frappe.call({
            method: "hamers_item_coding.eiva_cfo_reporting.evidence.get_postings", type: "GET",
            args: { report_name: report.report_name, filters, account, segment, offset },
        });
        if (segment !== dialog.get_value("segment")) return;
        const body = dialog.fields_dict.evidence.$wrapper.empty();
        const table = $("<table class='table table-bordered'>").appendTo(body);
        const header = $("<tr>").appendTo($("<thead>").appendTo(table));
        for (const label of [__("GL Entry"), __("Posting Date"), __("Account"), __("Debit"), __("Credit"), __("Voucher No"), __("Voucher Detail No")]) {
            $("<th>").text(label).appendTo(header);
        }
        const rows = $("<tbody>").appendTo(table);
        for (const item of message.rows) {
            const row = $("<tr>").appendTo(rows);
            const gl = $("<td>").appendTo(row);
            $("<a>").text(item.gl_entry).attr("href", frappe.utils.get_form_link("GL Entry", item.gl_entry)).appendTo(gl);
            for (const field of ["posting_date", "account", "debit", "credit"]) {
                $("<td>").text(item[field]).appendTo(row);
            }
            const voucher = $("<td>").appendTo(row);
            if (item.voucher_type && item.voucher_no) {
                $("<a>").text(item.voucher_no).attr("href", frappe.utils.get_form_link(item.voucher_type, item.voucher_no)).appendTo(voucher);
            }
            $("<td>").text(item.voucher_detail_no || "").appendTo(row);
        }
        if (offset > 0) $("<button class='btn btn-default btn-sm mr-2'>").text(__("Previous")).on("click", () => load(Math.max(0, offset - 50))).appendTo(body);
        if (message.next_offset !== null) $("<button class='btn btn-default btn-sm'>").text(__("Next")).on("click", () => load(message.next_offset)).appendTo(body);
    };
    dialog.fields_dict.segment.df.onchange = () => load(0);
    dialog.show();
    load(0);
};
