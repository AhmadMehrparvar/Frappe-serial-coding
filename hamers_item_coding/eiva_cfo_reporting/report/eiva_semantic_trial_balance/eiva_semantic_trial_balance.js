frappe.query_reports["Eiva Semantic Trial Balance"] = {
    collapsible_filters: true,
    separate_check_filters: true,
    get_datatable_options(options) {
        options.disableReorderColumn = true;
        return options;
    },
    after_datatable_render(datatable) {
        frappe.require("/assets/hamers_item_coding/js/eiva_trial_balance_headers.js", () => {
            eiva.finance.trial_balance_headers(datatable);
        });
    },
    onload(report) {
        frappe.require("/assets/hamers_item_coding/js/eiva_report_controls.js", () => eiva.finance.setup_report_controls(report, __("Advanced Filters"), __("Export Excel")));
        $(report.page.wrapper).off("click.eiva-evidence").on("click.eiva-evidence", "[data-eiva-evidence]", function (event) {
            event.preventDefault();
            const account = this.dataset.eivaEvidence;
            frappe.require("/assets/hamers_item_coding/js/eiva_evidence.js", () => eiva.finance.evidence(report, account));
        });
    },
    formatter(value, row, column, data, default_formatter) {
        if (column.fieldname === "account_name" && data?.evidence_account) {
            const account = frappe.utils.escape_html(data.evidence_account);
            return `<a href="#" data-eiva-evidence="${account}">${frappe.utils.escape_html(value)}</a>`;
        }
        return default_formatter(value, row, column, data);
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
        { fieldname: "account_level", label: __("Account Level"), fieldtype: "Select", reqd: 1,
            default: "general", options: [
                { label: __("Account Group"), value: "group" },
                { label: __("General Account"), value: "general" },
                { label: __("Subsidiary Account"), value: "subsidiary" },
                { label: __("Fixed Detail 1"), value: "fixed_detail_1" },
                { label: __("Fixed Detail 2"), value: "fixed_detail_2" },
            ] },
        { fieldname: "trial_balance_format", label: __("Trial Balance Format"), fieldtype: "Select", reqd: 1,
            default: "six", options: [
                { label: __("Two-column"), value: "two" },
                { label: __("Four-column"), value: "four" },
                { label: __("Six-column"), value: "six" },
            ] },
        { fieldname: "account_scope", label: __("Account Scope"), fieldtype: "Link", options: "Account",
            get_query: () => ({ filters: { company: frappe.query_report.get_filter_value("company") } }) },
        { fieldname: "finance_book", label: __("Finance Book"), fieldtype: "Link", options: "Finance Book" },
        { fieldname: "voucher_type", label: __("Voucher Type"), fieldtype: "Link", options: "DocType" },
        { fieldname: "voucher_subtype", label: __("Voucher Subtype"), fieldtype: "Select", options: "" },
        { fieldname: "voucher_category", label: __("Voucher Category"), fieldtype: "Select", options: "" },
        { fieldname: "cost_center", label: __("Cost Center"), fieldtype: "Link", options: "Cost Center" },
        { fieldname: "voucher_from", label: __("From Source Voucher"), fieldtype: "Data" },
        { fieldname: "voucher_to", label: __("To Source Voucher"), fieldtype: "Data" },
        { fieldname: "project", label: __("Project"), fieldtype: "Link", options: "Project" },
        { fieldname: "dimension_field", label: __("Additional Dimension Field"), fieldtype: "Data" },
        { fieldname: "dimension_value", label: __("Additional Dimension Value"), fieldtype: "Data" },
        { fieldname: "include_default_book_entries", label: __("Include Default Book Entries"), fieldtype: "Check", default: 1 },
        { fieldname: "show_net_values", label: __("Show Net Values"), fieldtype: "Check", default: 1 },
        { fieldname: "with_period_closing_entry_for_opening", label: __("Include Period Closing Entry for Opening"), fieldtype: "Check", default: 1 },
        { fieldname: "with_period_closing_entry_for_current_period", label: __("Include Period Closing Entry for Current Period"), fieldtype: "Check" },
        { fieldname: "show_unclosed_fy_pl_balances", label: __("Show Unclosed Fiscal Year Profit and Loss"), fieldtype: "Check" },
    ],
};
