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
    eiva.finance.enhance_collapse(report);
    report.page.add_inner_button(__("Clear filters"), async () => {
        const primary = new Set(["company", "fiscal_year", "from_date", "to_date", "account_level", "account_levels", "trial_balance_format", "balance_sheet_view", "comparison_year_1", "comparison_year_2", "comparison_year_3"]);
        const filters = report.filters.filter((filter) => !primary.has(filter.df.fieldname));
        report._no_refresh = true;
        try {
            for (const filter of filters) {
                await filter.set_value(filter.df.default ?? (filter.df.fieldtype === "Check" ? 0 : ""));
            }
        } finally {
            report._no_refresh = false;
        }
        report.previous_filters = null;
        report.refresh(true);
        report.page.page_form.trigger("eiva:filters-updated");
    });
    if (frappe.model.can_export(report.report_doc.ref_doctype)) {
        report.page.add_inner_button(excelLabel, () => report.export_report());
    }
};


eiva.finance.enhance_collapse = (report) => {
    const button = report.$collapse_button;
    if (!button) return;
    button.attr({role: "button", tabindex: "0"});
    const layout = () => {
        const collapsed = !report.filters_hidden;
        button.parent().css({display: "", "align-items": "", gap: ""});
        button.detach();
        report.filters.forEach((filter) => $(filter.wrapper).removeClass("hidden"));
        const inputs = report.filters.filter((filter) => filter.df.fieldtype !== "Check" && !$(filter.wrapper).hasClass("hide-control"));
        if (!inputs.length) return;
        const firstTop = inputs[0].wrapper.getBoundingClientRect().top;
        let count = 0;
        for (const filter of inputs) {
            if (Math.abs(filter.wrapper.getBoundingClientRect().top - firstTop) > 2) break;
            count++;
        }
        if (count) {
            report.filter_row_length = report.filters.indexOf(inputs[count - 1]) + 1;
            const wrapper = $(inputs[count - 1].wrapper);
            wrapper.append(button).css({display: "flex", "align-items": "center", gap: "5px"});
            report.handle_filter_styles(wrapper);
        }
        if (collapsed) {
            report.filters_hidden = true;
            report.toggle_filter_visiblity();
        }
    };
    layout();
    const update = () => {
        const expanded = !!report.filters_hidden;
        const hidden = report.filters.filter((filter) => $(filter.wrapper).hasClass("hidden") || (!expanded && filter.df.fieldtype === "Check"));
        const active = hidden.filter((filter) => {
            const value = filter.get_value();
            const initial = filter.df.default ?? (filter.df.fieldtype === "Check" ? 0 : "");
            return JSON.stringify(value ?? "") !== JSON.stringify(initial);
        }).length;
        button.attr({"aria-expanded": String(expanded), "aria-label": expanded ? __("Collapse filters") : __("Expand filters")});
        button.find(".eiva-active-count").remove();
        if (active) $("<span class='eiva-active-count'></span>").text(active).appendTo(button);
    };
    button.off("click.eiva keydown.eiva").on("click.eiva", () => setTimeout(update, 0)).on("keydown.eiva", (event) => {
        if (event.key === "Enter" || event.key === " ") { event.preventDefault(); button.trigger("click"); }
    });
    report.page.page_form.off("change.eiva input.eiva eiva:filters-updated.eiva")
        .on("change.eiva input.eiva", "input,select", () => setTimeout(update, 0))
        .on("eiva:filters-updated.eiva", update);
    let resizeTimer;
    $(window).off("resize.eiva-finance").on("resize.eiva-finance", () => {
        clearTimeout(resizeTimer);
        resizeTimer = setTimeout(() => {
            if (frappe.query_report !== report || !button.closest("body").length) return;
            layout();
            update();
        }, 150);
    });
    update();
};
