frappe.ui.form.on("Eiva CFO Balance Sheet Profile", {
    setup(frm) {
        frm.set_query("account", "retained_earnings_accounts", () => ({
            filters: {
                company: frm.doc.company || "",
                root_type: "Equity",
                is_group: 0,
                disabled: 0,
            },
        }));
    },
});
