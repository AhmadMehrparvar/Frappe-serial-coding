(() => {
    const root = document.getElementById("s07");
    const status = document.getElementById("status");
    const output = document.getElementById("results");
    const years = ["_Test Fiscal Year 2025", "2026", "_Test Fiscal Year 2027"];
    let language = "fa";
    let previous;
    let requestId = 0;
    const text = (fa, en) => language === "fa" ? fa : en;
    const node = (tag, content, cls) => {
        const el = document.createElement(tag);
        if (content !== undefined) el.textContent = content;
        if (cls) el.className = cls;
        return el;
    };
    function render(data) {
        previous = data;
        output.replaceChildren();
        root.dir = language === "fa" ? "rtl" : "ltr";
        const notice = node("p", text("این پیش‌نمایش به هیچ وجه تأیید مالی یا آمادگی تولید نیست.", "This preview is not financially approved or production ready."), "s07-warning");
        output.append(notice);
        data.years.forEach(y => {
            output.append(node("p", `${y.fiscal_year}: ${y.start_date} – ${y.as_of_date} | ${y.native.currency} | ${text("دفتر مالی", "Finance book")}: ${data.finance_book || text("پیش‌فرض", "Default")}`));
            const f = y.formula_inclusion;
            output.append(node("p", `${text("پوشش انتخاب حساب", "Account selection")}: ${y.selection_coverage.status} | ${text("فرمول S05", "Formula S05")}: ${f.status} | ${text("فرمول یکپارچه", "Integrated formula")}: ${f.integrated_status || "NOT VERIFIED"} | ${text("معنای سود بومی", "Native profit semantics")}: ${y.native_profit_semantics.status} | ${text("نگاشت سطح حساب", "Semantic mapping")}: ${y.semantic_mapping_review} | ${text("آمادگی نمونه", "Preview readiness")}: ${y.overall_readiness}`));
            if (y.diagnostics.length) output.append(node("p", y.diagnostics.join("; "), "s07-warning"));
        });
        output.append(node("p", text("سود انباشته به‌طور مستقل شناسایی نشده است.", "Retained earnings: not separately identified.")));
        if (data.years.some(y => !y.prototype || !y.presentation)) {
            output.append(node("p", text("نمایش مبالغ ممکن نیست: نتیجه تأیید نشده است.", "Amounts unavailable: result not verified."), "s07-warning"));
            return;
        }
        const wrapper = node("div", undefined, "s07-scroll");
        const table = node("table");
        const head = node("tr");
        head.append(node("th", text("دارایی‌ها", "Assets")));
        data.years.forEach(y => head.append(node("th", y.fiscal_year)));
        head.append(node("th", text("حقوق مالکانه و بدهی‌ها", "Equity and liabilities")));
        data.years.forEach(y => head.append(node("th", y.fiscal_year)));
        table.append(head);
        const lines = [
            [["دارایی‌ها", "Assets", "asset"], ["حقوق مالکانه", "Equity", "equity"]],
            [["جمع دارایی‌ها", "Assets subtotal", "asset"], ["جمع حقوق مالکانه", "Equity subtotal", "equity"]],
            [null, ["بدهی‌ها", "Liabilities", "liability"]],
            [null, ["جمع بدهی‌ها", "Liabilities subtotal", "liability"]],
            [null, ["سود / زیان سال جاری", "Current-year profit / loss", "current_profit"]],
            [null, ["سود / زیان سنوات قبل بسته‌نشده", "Unclosed prior profit / loss", "unclosed_profit"]],
            [["جمع کل دارایی‌ها", "Total assets", "asset_total"], ["جمع حقوق مالکانه و بدهی‌ها", "Total equity and liabilities", "credit_total"]],
        ];
        const amount = (y, key) => `${new Intl.NumberFormat(language === "fa" ? "fa-IR" : "en-US", {maximumFractionDigits: 2}).format(y.prototype[key])} ${y.native.currency}`;
        lines.forEach((pair, i) => {
            const row = node("tr", undefined, i === lines.length - 1 ? "s07-total" : "");
            pair.forEach(side => {
                row.append(node("td", side ? text(side[0], side[1]) : ""));
                data.years.forEach(y => row.append(node("td", side ? amount(y, side[2]) : "", "s07-money")));
            });
            table.append(row);
        });
        wrapper.append(table); output.append(wrapper);
        data.years.forEach(y => output.append(node("p", `${text("اختلاف", "Difference")} ${y.fiscal_year}: ${amount(y, "reconciliation_difference")}`)));
    }
    document.getElementById("language").addEventListener("click", () => { language = language === "fa" ? "en" : "fa"; if (previous) render(previous); });
    function openOutput(kind) {
        const first = years.indexOf(document.getElementById("year1").value);
        const last = years.indexOf(document.getElementById("year2").value);
        if (first < 0 || last < first) { status.textContent = text("بازه سال مالی نامعتبر است", "Invalid fiscal-year range"); return; }
        const params = new URLSearchParams({ fiscal_years: JSON.stringify(years.slice(first, last + 1)),
            finance_book: document.getElementById("book").value,
            include_default_book_entries: document.getElementById("default-book").checked ? "1" : "0" });
        let path = "/s07-print-preview";
        if (kind !== "print") {
            path = "/api/method/hamers_item_coding.eiva_cfo_reporting.s07_output.download";
            params.set("kind", kind);
        }
        window.open(`${path}?${params.toString()}`, "_blank", "noopener");
    }
    ["xlsx"].forEach(kind => document.getElementById(kind).addEventListener("click", () => openOutput(kind)));
    document.getElementById("print-preview").addEventListener("click", () => openOutput("print"));
    document.getElementById("run").addEventListener("click", () => {
        const first = years.indexOf(document.getElementById("year1").value);
        const last = years.indexOf(document.getElementById("year2").value);
        const currentRequest = ++requestId;
        previous = null;
        output.replaceChildren();
        if (first < 0 || last < first) { status.textContent = text("بازه سال مالی نامعتبر است", "Invalid fiscal-year range"); return; }
        status.textContent = text("در حال دریافت...", "Loading...");
        frappe.call({method: "hamers_item_coding.eiva_cfo_reporting.s07_preview.preview", type: "GET", args: {
            fiscal_years: JSON.stringify(years.slice(first, last + 1)), finance_book: document.getElementById("book").value,
            include_default_book_entries: document.getElementById("default-book").checked ? 1 : 0,
        }, callback: r => { if (currentRequest === requestId && r.message) { render(r.message); status.textContent = ""; } },
        error: () => { if (currentRequest !== requestId) return; output.replaceChildren(); status.textContent = text("اجرای گزارش ناموفق بود. دسترسی، تنظیمات و فیلترها را بررسی کنید.", "Report failed. Check access, settings and filters."); }});
    });
})();
