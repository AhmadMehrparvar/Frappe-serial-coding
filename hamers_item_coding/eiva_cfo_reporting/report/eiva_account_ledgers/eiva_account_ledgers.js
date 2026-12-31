frappe.query_reports["Eiva Account Ledgers"] = {
    collapsible_filters: true,
    separate_check_filters: true,
    tree: true,
    name_field: "account_name",
    initial_depth: 2,
    async onload(report) {
        const levels = report.get_filter("account_levels");
        await levels.set_options();
        levels.update_status();
        if (!report.get_filter_value("account_levels")?.length) {
            await report.get_filter("account_levels").set_value(["general"]);
        }
        await frappe.require("/assets/hamers_item_coding/js/eiva_report_controls.js");
        eiva.finance.setup_report_controls(report, __("Advanced Filters"), __("Export Excel"));
    },
    filters: [
        { fieldname: "company", label: __("Company"), fieldtype: "Link", options: "Company", reqd: 1,
            default: frappe.defaults.get_user_default("Company") },
        { fieldname: "fiscal_year", label: __("Fiscal Year"), fieldtype: "Link", options: "Fiscal Year", reqd: 1,
            default: erpnext.utils.get_fiscal_year(frappe.datetime.get_today()) },
        { fieldname: "from_date", label: __("From Date"), fieldtype: "Date", reqd: 1,
            default: erpnext.utils.get_fiscal_year(frappe.datetime.get_today(), true)[1] },
        { fieldname: "to_date", label: __("To Date"), fieldtype: "Date", reqd: 1,
            default: erpnext.utils.get_fiscal_year(frappe.datetime.get_today(), true)[2] },
        { fieldname: "account_levels", label: __("Account Levels"), fieldtype: "MultiSelectList", reqd: 1,
            default: ["general"], get_data: (txt) => [
                { label: __("General Account"), value: "general", description: "" },
                { label: __("Subsidiary Account"), value: "subsidiary", description: "" },
                { label: __("Fixed Detail 1"), value: "fixed_detail_1", description: "" },
                { label: __("Fixed Detail 2"), value: "fixed_detail_2", description: "" },
                { label: __("Floating Detail"), value: "floating", description: "" },
            ].filter(({ label, value }) => !txt || label.includes(txt) || value.includes(txt)) },
        { fieldname: "account_scope", label: __("Account Scope"), fieldtype: "Link", options: "Account",
            get_query: () => ({ filters: { company: frappe.query_report.get_filter_value("company") } }) },
        { fieldname: "finance_book", label: __("Finance Book"), fieldtype: "Link", options: "Finance Book" },
        { fieldname: "voucher_type", label: __("Voucher Type"), fieldtype: "Link", options: "DocType" },
        { fieldname: "voucher_subtype", label: __("Voucher Subtype"), fieldtype: "Select", options: "" },
        { fieldname: "voucher_category", label: __("Voucher Category"), fieldtype: "Select", options: "" },
        { fieldname: "cost_center", label: __("Cost Center"), fieldtype: "Link", options: "Cost Center" },
        { fieldname: "project", label: __("Project"), fieldtype: "Link", options: "Project" },
        { fieldname: "voucher_from", label: __("From Source Voucher"), fieldtype: "Data" },
        { fieldname: "voucher_to", label: __("To Source Voucher"), fieldtype: "Data" },
        { fieldname: "ledger_from", label: __("From Ledger Number"), fieldtype: "Data" },
        { fieldname: "ledger_to", label: __("To Ledger Number"), fieldtype: "Data" },
        { fieldname: "dimension_field", label: __("Additional Dimension Field"), fieldtype: "Data" },
        { fieldname: "dimension_value", label: __("Additional Dimension Value"), fieldtype: "Data" },
        { fieldname: "floating_axis", label: __("Floating Axis (party or dimension field)"), fieldtype: "Data", default: "party" },
        { fieldname: "include_default_book_entries", label: __("Include Default Book Entries"), fieldtype: "Check", default: 1 },
        { fieldname: "show_net_values", label: __("Show Net Values"), fieldtype: "Check", default: 1 },
        { fieldname: "with_period_closing_entry_for_opening", label: __("Include Period Closing Entry for Opening"), fieldtype: "Check", default: 1 },
        { fieldname: "with_period_closing_entry_for_current_period", label: __("Include Period Closing Entry for Current Period"), fieldtype: "Check" },
        { fieldname: "show_unclosed_fy_pl_balances", label: __("Show Unclosed Fiscal Year Profit and Loss"), fieldtype: "Check" },
        { fieldname: "show_details", label: __("Show Posting Details"), fieldtype: "Check" },
    ],
};
