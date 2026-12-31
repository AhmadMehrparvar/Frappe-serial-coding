# Stabilization 1: existing Eiva reports

## Scope and environment

The checks used the disposable Cloud worker site `hamers.localhost`, with
Frappe 16.65.0, ERPNext 16.62.0, and app `hamers_item_coding` at
`9d02eb5b94973572582058d1373b7d92830e8b0e`. The worker database port was
13317. The installed app was the checkout under test. No production company,
accounting rows, approved mappings, or permissions were changed.

The browser used a temporary finance user without System Manager. The test
users and sessions were removed after each run. Screenshots and sample
workbooks in `docs/evidence/stabilization-1/` contain synthetic data.

## Results

| Check | Result | Evidence |
| --- | --- | --- |
| Open Trial Balance, Account Ledgers, Balance Sheet in Desk | PASS | Persian screenshots in `docs/evidence/stabilization-1/` |
| Trial Balance two/four/six monetary formats | PASS | Browser switched two, four, six, two, six; grouped Persian headings appeared in 1/2/3/1/3 groups. |
| Native Trial Balance reconciliation | PASS | For S00 Synthetic IRR, 2026: opening Dr/Cr 1,000/1,000; turnover 50,165/50,165; closing 51,120/51,120, native and Eiva. |
| Account Ledger reconciliation | PASS | Eiva turnover was 50,165/50,165. Native General Ledger includes the 120/120 Period Closing Voucher; excluding that voucher to match Eiva's default scope gives 50,165/50,165. |
| Ledger source links | PASS (server output) | 15 detail rows had GL Entry and source-document references. Clicking links in the browser was not separately checked. |
| Three-year two-sided comparison | PASS (isolated S09 evidence) | Independently calculated 2025/2026/2027 totals are 1,000/51,075/51,275 IRR. See `s09-integrated-balance-sheet.md`. |
| Finance user without System Manager | PASS | Opened reports and the permitted two-sided view. |
| Unauthorized, account-restricted, other-company user | PASS | Requests were denied with HTTP 403; the restricted user was not given partial statements. |
| Excel export | PASS | Trial Balance and Ledger exports returned 200; workbook amount cells were numeric and included 50,165. Sample files are included. |
| Native Print Preview | PASS | Trial Balance and Ledger print pages showed the report amount and IRR label. Balance Sheet preview was also checked in the S09 browser evidence. |
| Server-generated report PDF | BLOCKED | The actual report PDF route returned HTTP 500 because `wkhtmltopdf` is unavailable. Browser printing is not counted as server PDF. |
| Full visible-filter matrix, every drill-down click, account-restricted browser UI, narrow-screen and English screenshots | NOT TESTED | Existing unsupported-filter rejection remains in the two-sided view; these interactions need separate verification. |

The S00 account-level mapping has nine uncovered posting accounts. The
screens display the coverage warning. This work did not add or approve
mappings. Semantic/current versus non-current classifications are not
verified. The two-sided Balance Sheet remains an experimental view restricted
to the marked disposable worker, S00 Synthetic IRR, and its explicit
unapproved template references.

The previously recorded S09 synthetic checks include current loss -200 IRR,
unclosed prior profit 75 IRR, closing-voucher handling, omitted accounts and
overlap. They are isolated test evidence, not a reconciliation of a real
company and not CFO approval. No new application source code changed in this
stabilization handoff.

## Quick check

`./scripts/verify.sh fast` reported the Harness feature evidence, local skill
pins, and app security-pattern checks as PASS. Ruff could not run because Ruff
is not installed in the current environment. The interrupted combined
S02-S09 test process produced no final test summary and is not reported as a
pass for this handoff.

## Local installation handoff

This section records the original demo handoff. For an existing installation
from `main`, use the [upgrade candidate handoff](eiva-main-upgrade.md).

The Frappe app identity is `hamers_item_coding`. Supported versions for this
work are Frappe 16 and ERPNext 16. The two-sided preview is not cleared for a
normal local company. It is intentionally guarded by disposable-site checks
and experimental configuration.

For a standard Bench installation, first back up the existing site and files:

```bash
cd /path/to/frappe-bench
bench --site <site-name> backup --with-files
```

Keep the current app checkout and user changes safe. Fetch this branch and
review the diff before switching:

```bash
cd apps/hamers_item_coding
git status --short
git fetch origin codex/eiva-cfo-demo-stabilized
git log --oneline --decorate -5 origin/codex/eiva-cfo-demo-stabilized
```

If the checkout is clean and the site already has the app installed, switch
the app checkout to the branch, then run:

```bash
git switch --track origin/codex/eiva-cfo-demo-stabilized
cd /path/to/frappe-bench
bench --site <site-name> migrate
bench build --app hamers_item_coding
bench restart
```

Do not run `install-app` when the app is already installed. Check the site
version and test the reports before using them. Existing Eiva settings,
approved account-level mappings, report enable flags and permissions remain
site data. Configure or review them manually; do not copy synthetic template
references to the user's company.

For rollback, restore the pre-update database and files backup using the
Bench restore procedure, then switch the app checkout to its recorded prior
commit, run `bench --site <site-name> migrate`, rebuild the app assets, and
restart Bench. Restore both database and files when the app update changed
metadata or attachments.

For Docker, run the equivalent commands inside the existing Bench container
and use that deployment's site volume and backup procedure. The user's
container names, compose file, site name, database access and service manager
are unknown, so no Docker command is guessed here. This handoff did not
install or change the user's localhost.

Server PDF needs a supported `wkhtmltopdf` build in the target environment.
Install and verify that dependency using the host's supported Frappe v16
deployment guide before relying on report PDF export.
