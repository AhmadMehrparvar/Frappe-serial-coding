frappe.provide("eiva.finance");

eiva.finance.setup_report_controls = (report, advancedLabel, excelLabel) => {
    const basic = new Set(["company", "fiscal_year", "from_date", "to_date", "account_level",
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
