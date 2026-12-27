frappe.provide("eiva.finance");

// DataTable 1.22 renders one header row. Keep its original cells and controls.
eiva.finance.trial_balance_headers = (table) => {
    if (table.eivaHeaderCleanup) table.eivaHeaderCleanup();
    const header = table.header;
    const groups = [
        ["opening_debit", "opening_credit", __("Opening Balance")],
        ["debit", "credit", __("Period Turnover")],
        ["closing_debit", "closing_credit", __("Closing Balance")],
    ];
    let resizeObserver;
    let dimensions = "";
    let frame;
    let stopped = false;
    const mutationObserver = new MutationObserver(schedule);

    function schedule() {
        if (!stopped && !frame) frame = requestAnimationFrame(render);
    }

    function render() {
        frame = null;
        if (!header.isConnected) return;
        mutationObserver.disconnect();
        if (resizeObserver) resizeObserver.disconnect();
        const row = header.querySelector(".dt-row-header");
        if (!row) {
            mutationObserver.observe(header, { childList: true, subtree: true });
            return;
        }
        header.querySelector(".eiva-group-headers")?.remove();
        const columns = table.datamanager.getColumns();
        const parent = document.createElement("div");
        parent.className = "eiva-group-headers";
        parent.setAttribute("role", "row");
        Object.assign(parent.style, { position: "relative", height: "32px", width: `${row.offsetWidth}px` });
        row.parentNode.insertBefore(parent, row);
        const origin = parent.getBoundingClientRect();
        for (const [debit, credit, label] of groups) {
            const first = columns.find((col) => col.id === debit);
            const second = columns.find((col) => col.id === credit);
            if (!first || !second) continue;
            const debitCell = row.querySelector(`.dt-cell--header-${first.colIndex}`);
            const creditCell = row.querySelector(`.dt-cell--header-${second.colIndex}`);
            if (!debitCell || !creditCell) continue;
            const a = debitCell.getBoundingClientRect();
            const b = creditCell.getBoundingClientRect();
            if (!a.width || !b.width) continue;
            const cell = document.createElement("div");
            cell.setAttribute("role", "columnheader");
            cell.setAttribute("aria-colspan", "2");
            cell.textContent = label;
            Object.assign(cell.style, {
                position: "absolute", left: `${Math.min(a.left, b.left) - origin.left}px`,
                width: `${Math.max(a.right, b.right) - Math.min(a.left, b.left)}px`,
                height: "32px", display: "flex", alignItems: "center", justifyContent: "center",
                border: "1px solid var(--dt-border-color)", background: "var(--dt-header-cell-bg)",
                fontWeight: "bold", overflow: "hidden", whiteSpace: "nowrap",
            });
            parent.appendChild(cell);
            for (const [element, title] of [[debitCell, __("Debit")], [creditCell, __("Credit")]]) {
                const content = element.querySelector(".dt-cell__content");
                const text = content && [...content.childNodes].find((node) => node.nodeType === Node.TEXT_NODE);
                if (text) text.nodeValue = title;
                element.setAttribute("aria-label", `${label} ${title}`);
            }
        }
        resizeObserver = new ResizeObserver((entries) => {
            const next = entries.map((entry) => `${entry.target.className}:${entry.contentRect.width}`).join("|");
            if (next !== dimensions) {
                dimensions = next;
                schedule();
            }
        });
        row.querySelectorAll(".dt-cell--header").forEach((cell) => resizeObserver.observe(cell));
        mutationObserver.observe(header, { childList: true, subtree: true });
    }

    table.eivaHeaderCleanup = () => {
        stopped = true;
        mutationObserver.disconnect();
        if (resizeObserver) resizeObserver.disconnect();
        if (frame) cancelAnimationFrame(frame);
        header.querySelector(".eiva-group-headers")?.remove();
    };
    render();
};
