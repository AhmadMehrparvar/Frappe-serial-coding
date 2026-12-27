frappe.provide("eiva.finance");

eiva.finance.setup_report_controls = (report, advancedLabel, excelLabel) => {
    const type = report.get_filter("voucher_type");
    const subtype = report.get_filter("voucher_subtype");
    if (type && subtype) {
        const updateSubtypes = async () => {
            const voucherType = type.get_value();
            const response = voucherType ? await frappe.call({
                method: "hamers_item_coding.eiva_cfo_reporting.options.voucher_subtypes",
                type: "GET",
                args: { voucher_type: voucherType, report: report.report_name },
            }) : { message: [] };
            if (voucherType !== type.get_value()) return;
            const value = subtype.get_value();
            subtype.df.options = ["", ...(response.message || [])].join("\n");
            subtype.refresh();
            if (value && !(response.message || []).includes(value)) subtype.set_value("");
        };
        type.$input.on("change.eiva-subtypes", updateSubtypes);
        updateSubtypes();
    }
    const category = report.get_filter("voucher_category");
    if (category) {
        frappe.call({
            method: "hamers_item_coding.eiva_cfo_reporting.options.voucher_categories",
            type: "GET",
            args: { report: report.report_name },
            callback: ({ message }) => {
                const selected = category.get_value();
                category.df.options = ["", ...(message || [])].join("\n");
                category.refresh();
                if (selected) category.set_value(selected);
            },
        });
    }
    const basic = new Set(["company", "fiscal_year", "from_date", "to_date", "trial_balance_format", "account_level",
        "account_levels", "finance_book", "show_details"]);
    const advanced = report.filters.filter((filter) => !basic.has(filter.df.fieldname));
    let expanded = advanced.some((filter) => {
        const value = filter.get_value();
        return Boolean(value) && String(value) !== String(filter.df.default || "");
    });
    const update = () => {
        for (const filter of advanced) filter.$wrapper.toggle(expanded);
        button.attr("aria-expanded", String(expanded));
    };
    const button = report.page.add_inner_button(advancedLabel, () => {
        expanded = !expanded;
        update();
    });
    if (frappe.model.can_export(report.report_doc.ref_doctype)) {
        report.page.add_inner_button(excelLabel, () => report.export_report());
    }
    update();
};
