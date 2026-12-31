const eivaS09LegacyFields = ["fiscal_year", "from_date", "to_date", "account_level", "account_scope", "voucher_type", "voucher_subtype", "voucher_category", "voucher_from", "voucher_to", "cost_center", "project", "dimension_field", "dimension_value"];
const eivaS09YearFields = ["comparison_year_1", "comparison_year_2", "comparison_year_3"];

function eivaS09TwoSided(report) {
    return ["two_sided", "company_two_sided"].includes(report.get_filter_value("balance_sheet_view", false));
}

function eivaS09WaitForYear(report, message = __("Select the first fiscal year to run the two-sided view.")) {
    if (report.last_ajax) report.last_ajax.abort();
    report.data = [];
    report.hide_loading_screen();
    report.toggle_report(false);
    report.toggle_print_buttons(false);
    report.toggle_message(true, message);
}

function eivaS09InstallRefreshGate(report) {
    if (report._s09_refresh_installed) return;
    const refresh = frappe.views.QueryReport.prototype.refresh;
    report.refresh = frappe.utils.throttle((...args) => {
        if (report.report_name === "Eiva Semantic Balance Sheet" && eivaS09TwoSided(report)) {
            const first = report.get_filter_value("comparison_year_1", false);
            const second = report.get_filter_value("comparison_year_2", false);
            const third = report.get_filter_value("comparison_year_3", false);
            if (!first || (third && !second)) {
                eivaS09WaitForYear(report, !first ? __("Select the first fiscal year to run the two-sided view.") : __("Select the second fiscal year before the third."));
                return Promise.resolve();
            }
        }
        return refresh.apply(report, args);
    }, 300);
    report._s09_refresh_installed = true;
}

async function eivaS09SetView(report, initial = false) {
    const twoSided = eivaS09TwoSided(report);
    report._no_refresh = true;
    try {
        if (twoSided && !report._s09_active) {
            report._s09_saved = {};
            for (const name of eivaS09LegacyFields) {
                const field = report.get_filter(name, false);
                if (!field) continue;
                report._s09_saved[name] = {value: field.get_value(), required: field.df.reqd};
                field.df.reqd = 0;
                await field.set_value("");
            }
        } else if (!twoSided && report._s09_active) {
            for (const name of eivaS09YearFields) await report.get_filter(name).set_value("");
            for (const [name, saved] of Object.entries(report._s09_saved || {})) {
                const field = report.get_filter(name);
                field.df.reqd = saved.required;
                await field.set_value(saved.value || "");
            }
        }
        for (const name of eivaS09LegacyFields) report.toggle_filter_display(name, twoSided);
        for (const name of eivaS09YearFields) report.toggle_filter_display(name, !twoSided);
        report._s09_active = twoSided;
        if (window.eiva?.finance?.enhance_collapse) window.eiva.finance.enhance_collapse(report);
    } finally { report._no_refresh = false; }
    if (!initial) {
        if (report.get_filter_value("balance_sheet_view") === "two_sided") frappe.show_alert({message: __("Unapproved synthetic preview: semantic and analytical filters are unavailable."), indicator: "orange"}, 8);
        report.previous_filters = null;
        if (twoSided && !report.get_filter_value("comparison_year_1")) {
            eivaS09WaitForYear(report);
            return;
        }
        report.refresh(true);
    }
}

frappe.query_reports["Eiva Semantic Balance Sheet"] = {
    collapsible_filters: true,
    separate_check_filters: true,
    onload(report) {
        eivaS09InstallRefreshGate(report);
        report._s09_active = false;
        report._s09_saved = null;
        const viewReady = eivaS09SetView(report, true);
        frappe.require("/assets/hamers_item_coding/js/eiva_report_controls.js", () => eiva.finance.setup_report_controls(report, __("Advanced Filters"), __("Export Excel")));
        $(report.page.wrapper).off("click.eiva-evidence").on("click.eiva-evidence", "[data-eiva-evidence]", function (event) {
            event.preventDefault();
            const account = this.dataset.eivaEvidence;
            frappe.require("/assets/hamers_item_coding/js/eiva_evidence.js", () => eiva.finance.evidence(report, account));
        });
        return viewReady;
    },
    formatter(value, row, column, data, default_formatter) {
        if (column.fieldname === "asset_label" || column.fieldname === "credit_label") {
            return frappe.utils.escape_html(value ?? "");
        }
        if (column.fieldname === "account_name" && data?.evidence_account) {
            const account = frappe.utils.escape_html(data.evidence_account);
            return `<a href="#" data-eiva-evidence="${account}">${frappe.utils.escape_html(value)}</a>`;
        }
        return default_formatter(value, row, column, data);
    },
    filters: [
        { fieldname: "balance_sheet_view", label: __("Balance Sheet View"), fieldtype: "Select", options: [
            { label: __("Semantic view"), value: "" },
            { label: __("Company two-sided Balance Sheet"), value: "company_two_sided" },
            { label: __("Two-sided test preview"), value: "two_sided" },
        ], on_change: report => eivaS09SetView(report) },
        { fieldname: "comparison_year_1", label: __("First fiscal year"), fieldtype: "Link", options: "Fiscal Year" },
        { fieldname: "comparison_year_2", label: __("Second fiscal year"), fieldtype: "Link", options: "Fiscal Year" },
        { fieldname: "comparison_year_3", label: __("Third fiscal year"), fieldtype: "Link", options: "Fiscal Year" },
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
        { fieldname: "dimension_field", label: __("Additional Dimension Field"), fieldtype: "Data" },
        { fieldname: "dimension_value", label: __("Additional Dimension Value"), fieldtype: "Data" },
        { fieldname: "include_default_book_entries", label: __("Include Default Book Entries"), fieldtype: "Check", default: 1 },
    ],
};
