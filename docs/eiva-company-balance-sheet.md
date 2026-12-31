# Company two-sided Balance Sheet

The company view is part of Eiva Semantic Balance Sheet. It runs an
independent native ERPNext Balance Sheet for each selected year. The
verified native pair is Frappe 16.65.0 and ERPNext 16.62.0.

1. Migrate the app on a test copy of the site.
2. Create an enabled Financial Report Template of type Balance Sheet.
3. Define approved non-current and current Account Data rows for assets and liabilities. Use Closing Balance.
4. Place assets on the first segment. Put equity followed by liabilities in the second segment after a Column Break.
5. Use calculated asset and liability subtotals. Each must reference exactly its two section rows.
6. Add separate visible Calculated Amount rows with formula 0 for current-year and unclosed prior-year profit.
7. Add both aligned grand totals in a new section. Include every component exactly once.
8. Open Eiva CFO Balance Sheet Profile. Set the company, template and explicit row references.
9. Enable and save the profile after a financial reviewer approves the template and sections.
10. Select Company two-sided Balance Sheet in Eiva Semantic Balance Sheet and choose the company and up to three consecutive years.

For example, with NCA and CA as asset sections and NCL and CL as liability
sections, use NCA+CA for A and NCL+CL for L. With E, NP and UP as equity and
the two profit placeholders, the final formulas can be A and E+L+NP+UP.
Use the native credit sign for equity and liabilities. This example gives
the formula structure only. Use explicit, approved account selectors. A
filter naming a group account does not select that group as a posting account.

Only a System Manager can maintain the profile. A report user still needs
report, template, company and full ledger access. If the template changes,
the report stops until the profile is reviewed and saved again. Missing or
overlapping account selections, invalid formula paths, unsupported scope or
inconsistent native totals prevent display. Disable the profile to withdraw
the company view.

Ledger and voucher ranges, dimension filters, presentation currency and
semantic account levels are outside
this view. The company view rejects unsupported filters. The synthetic
preview remains on its original isolated route and guard.

## Cloud verification

The new DocType migrated on the disposable worker. No HamersPlasma record
was present there. A temporary profile and template for the synthetic IRR
company reconciled both sides to 1,000, 51,075 and 51,275 IRR. The focused
test also checked missing configuration, unsupported filters, template
drift and coverage overlap. The existing 60 finance regression tests passed.

The Bench PATH includes patched wkhtmltopdf 0.12.6.1 through the Cloud
workspace link /workspace/.hamers-cloud/bin/wkhtmltopdf. The installed
binary is the upstream Bookworm amd64 build extracted to a user-owned
directory. The OS package database was not modified.

Native Frappe PDF output returned HTTP 200 for an Accounts Manager
without System Manager in English and Persian. The page rendered landscape
A4 and the Persian version placed assets on the right. The PDF contained
IRR and the checked amounts of 51,075 and 51,275. Unauthorized, restricted
and other-company requests returned 403. Temporary test profiles, templates,
users and sessions were removed.
Native Trial Balance and Account Ledgers PDFs also returned HTTP 200 and
included the synthetic period turnover of 50,165 IRR.

HamersPlasma still needs a reviewed company template and acceptance on a
site copy with its actual data. The Cloud PDF test does not install the
dependency on another Bench.

## Closing baseline for retained earnings

The configured report and raw native ERPNext output matched the following
synthetic balances. The test uses the default Finance Book scope and runs
each year independently. Figures are IRR. Total is the same on both sides.

| Closing state | Year | Liabilities | Equity | Current profit or loss | Unclosed prior profit | Total |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| Submitted 2026 closing voucher | 2026 | 25,000 | 26,075 | 0 | 0 | 51,075 |
| Submitted 2026 closing voucher | 2027 | 25,000 | 26,275 | 0 | 0 | 51,275 |
| Submitted 2026 closing voucher and 2027 loss | 2026 | 25,000 | 26,075 | 0 | 0 | 51,075 |
| Submitted 2026 closing voucher and 2027 loss | 2027 | 25,000 | 26,275 | -200 | 0 | 51,075 |
| Cancelled 2026 closing voucher and 2027 loss | 2026 | 25,000 | 26,000 | 75 | 0 | 51,075 |
| Cancelled 2026 closing voucher and 2027 loss | 2027 | 25,000 | 26,200 | -200 | 75 | 51,075 |

For 2027 with the same loss, the 75 moves between equity and unclosed
prior profit. It never appears in both. An independent retained earnings
line must leave these statement totals unchanged.

The opt-in test is in `hamers_item_coding.eiva_cfo_reporting.test_company_balance_sheet`.
Run it with Bench Python, initialized on the marked disposable worker,
and `EIVA_COMPANY_TEST=1`. The test uses an existing submitted synthetic
closing voucher, a temporary loss journal and a rollback savepoint. It
confirms that the closing voucher is still submitted after rollback.
This baseline does not establish a retained earnings account for HamersPlasma.

All 62 finance tests and 13 Harness tests passed. The row fingerprints
for companies, accounts, GL entries, items, item groups and code allocations
matched before and after the finance suite.

## Disclose retained earnings

In the company profile, add the finance-approved accounts under **Reviewed
Retained Earnings Accounts**. Select enabled posting accounts under Equity
in the same company. A group, a disabled account or a duplicate is invalid.
The account must be covered once by the reviewed template's equity row.
Migrate the app before using the new profile table.

The report prints the sum of these signed balances separately within equity.
It uses the same year, Finance Book and verified native account amounts as
the statement. It does not add the disclosure to equity or either grand
total. The same mapping is used for every selected year. If the list is
empty, the row says **Retained earnings (not separately identified)** and
leaves the amounts blank. A mapped zero is displayed as a number.

On the disposable IRR company, the submitted closing voucher left 75 IRR
in retained earnings for 2026 and 2027. The amount became zero when the
voucher was cancelled. An additional debit gave a signed balance of -10 IRR.
The configured view matched native account rows and the independently
verified statement totals in each case. No HamersPlasma mapping was applied.

The actual Persian Desk report, native Excel and native server PDF showed
0, 75 and 75 IRR for the mapped synthetic account across 2025–2027. Excel
stored them as numbers. The Accounts Manager could export the statement
without System Manager but could not read the profile. The unauthorized,
account-restricted and other-company requests received 403 for both outputs.
