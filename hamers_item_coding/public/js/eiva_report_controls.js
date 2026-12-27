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
        type.$input.off("change.eiva-subtypes").on("change.eiva-subtypes", updateSubtypes);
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
    const titles = {
        "Eiva Semantic Trial Balance": __("Semantic Trial Balance"),
        "Eiva Account Ledgers": __("Account Ledgers"),
        "Eiva Semantic Balance Sheet": __("Semantic Balance Sheet"),
    };
    if (titles[report.report_name]) report.page.set_title(titles[report.report_name]);
    eiva.finance.group_filters(report);
    if (frappe.model.can_export(report.report_doc.ref_doctype)) {
        report.page.add_inner_button(excelLabel, () => report.export_report());
    }
};


eiva.finance.group_filters = (report) => {
    const definitions = [
        [__("Accounts and Finance Book"), ["account_scope", "finance_book", "ledger_from", "ledger_to", "include_default_book_entries"]],
        [__("Documents and Voucher Number Range"), ["voucher_type", "voucher_subtype", "voucher_category", "voucher_from", "voucher_to"]],
        [__("Accounting Dimensions"), ["cost_center", "project", "dimension_field", "dimension_value", "floating_axis"]],
        [__("Calculation Settings"), ["show_net_values", "with_period_closing_entry_for_opening", "with_period_closing_entry_for_current_period", "show_unclosed_fy_pl_balances", "show_details"]],
    ];
    const form = report.page.page_form;
    form.addClass("eiva-finance-filters");
    if (!document.getElementById("eiva-finance-filter-styles")) {
        $("<style id='eiva-finance-filter-styles'>.eiva-finance-filters .control-label { display: block !important; visibility: visible !important; } .eiva-finance-filters[dir=rtl] input, .eiva-finance-filters[dir=rtl] select { direction: rtl; text-align: right; }</style>").appendTo("head");
    }
    for (const control of report.filters) {
        if (control.$wrapper.closest(".eiva-filter-groups").length) control.$wrapper.appendTo(form);
        if (control.df.fieldtype !== "Check" && !control.$wrapper.find(".eiva-filter-label").length) {
            const label = $("<label class='eiva-filter-label'></label>").text(__(control.df.label));
            const input = control.$wrapper.find("input,select,textarea").first();
            const id = input.attr("id") || frappe.dom.get_unique_id();
            input.attr("id", id);
            label.attr("for", id).css({display: "block", fontSize: "12px", marginBottom: "4px"});
            control.$wrapper.prepend(label);
        }
    }
    form.find(".eiva-filter-groups").remove();
    const groups = $('<div class="eiva-filter-groups"></div>').appendTo(form);
    groups.css({width: "100%", display: "grid", gap: "6px"});
    for (const [label, fields] of definitions) {
        const controls = fields.map((name) => report.get_filter(name)).filter(Boolean);
        if (!controls.length) continue;
        const section = $('<section class="eiva-filter-group"></section>').appendTo(groups);
        const button = $('<button type="button" class="btn btn-default btn-sm"></button>').appendTo(section);
        const count = $('<span class="eiva-filter-count"></span>');
        button.append(document.createTextNode(label + " "), count);
        const panel = $('<div class="eiva-filter-panel"></div>').appendTo(section);
        panel.css({display: "flex", flexWrap: "wrap", gap: "12px", padding: "10px 0"});
        const id = frappe.dom.get_unique_id();
        panel.attr("id", id);
        button.attr({"aria-expanded": "false", "aria-controls": id});
        panel.hide();
        for (const control of controls) {
            control.$wrapper.appendTo(panel).css({minWidth: "170px", flex: "1 1 190px", margin: "0"});
            control.$wrapper.find(".control-label").show();
        }
        if (fields.includes("voucher_from")) {
            $('<small class="text-muted w-100"></small>')
                .text(__("Select a voucher type before entering a source voucher range."))
                .appendTo(panel);
        }
        const updateCount = () => {
            const active = controls.filter((control) => {
                const value = control.get_value();
                const initial = control.df.default ?? "";
                const normalized = (item) => Array.isArray(item) ? JSON.stringify(item) : String(item ?? "");
                if (control.df.fieldtype === "Check") {
                    return String(Number(value || 0)) !== String(Number(initial || 0));
                }
                return normalized(value) !== normalized(initial) && !["", "0", "[]"].includes(normalized(value));
            }).length;
            count.text(active ? __("{0} active filters", [active]) : "");
        };
        button.on("click", () => {
            const open = button.attr("aria-expanded") !== "true";
            button.attr("aria-expanded", String(open));
            panel.toggle(open);
        });
        panel.on("change input", "input, select", () => setTimeout(updateCount, 0));
        updateCount();
    }
    if (frappe.boot.lang === "fa") {
        groups.attr("dir", "rtl").css("text-align", "right");
        form.attr("dir", "rtl").css("text-align", "right");
    }
};
