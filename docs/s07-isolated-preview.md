# S07 isolated Balance Sheet preview

## Scope

Status: PARTIAL. The app-owned `/s07-preview` page runs only on the marked `hamers.localhost` worker with MariaDB port 13317. It uses S02–S06 and the S07 segmented-column metadata correction. It does not change the public Eiva report. The route and API require the existing report, company, template, and full-ledger permissions. The report-enabled setting remains required. Guest and an existing non-finance user received HTTP 403 for the page and API.

The preview uses `S00 Synthetic IRR` and the separate `S07 UNAPPROVED Preview` Financial Report Template. Its references A, L, E, NP, UP, GTA, and GTL are experimental. The template is not an approved company mapping. The settings record was enabled on the disposable worker to allow the preview. No roles, permissions, approved mappings, or accounting documents were changed for this setup. The template is not installed on the operational site.

The site must be running with its own `sites` directory. From `/workspace/hamers-import-worker/sites`, the test server was started with:

```sh
/workspace/.hamers-cloud/bench/env/bin/gunicorn --bind 127.0.0.1:8004 --workers 2 --timeout 120 'frappe.app:application_with_statics()'
```

Open `http://hamers.localhost:8004/s07-preview` inside the Cloud computer with an authorized session. The address is local to this computer. Choose one to three consecutive fixture fiscal years and optionally a finance book. The page uses native Bootstrap controls. It is not a native Desk query report. Cost center, project, accounting dimensions, presentation currency, voucher, and ledger filters are unsupported. The API rejects extra filter parameters.

The UI reports S04 account selection, S05 formula status, S06 integrated formula status, native profit semantics, and preview readiness separately. PASS applies only to the isolated numeric check. It is not financial approval. Retained earnings remains not separately identified. The screen reads currency from the S03 native company result and values from S06. The native segmented presentation still carries the S07 corrected column metadata. The preview does not use native DataTable currency formatting.

## Evidence

The worker browser ran the one-year and 2025–2027 comparisons with the actual synthetic data. Persian RTL places assets on the right. English LTR, a narrow viewport, aligned totals, and repeated refresh were checked. Browser captures are in `/workspace/s07-evidence/`. The EUR and NOT VERIFIED display probe changed the browser response only. It tests display behavior, not an actual EUR company, conversion, or validator failure.

| Year | Expected / native / preview asset | Liability | Equity | Current profit | Unclosed prior | Credit total |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| 2025 | 1000 | 0 | 1000 | 0 | 0 | 1000 |
| 2026 after closing | 51075 | 25000 | 26075 | 0 | 0 | 51075 |
| 2027 after closing | 51275 | 25000 | 26275 | 0 | 0 | 51275 |

All values are IRR. Each difference is zero. S06 regression tests separately exercise the -200 loss and 75 unclosed-profit case, and missing, overlapping, and duplicated paths. Those cases were not shown in the browser in S07. The browser test did not alter accounting records.

At the initial S07 commit, the preview had no Excel or print output. Native Desk query-report Excel, Print Preview, and PDF remain NOT TESTED. See the follow-up below for app-owned output. The site's Print Settings select Chrome. `frappe.utils.pdf.get_chrome_pdf` produced a PDF for independent sample HTML after downloading its headless Chromium dependency. This does not test the preview or its currency labels. The legacy `get_pdf` path failed because `wkhtmltopdf` is absent. Do not treat either result as a report PDF acceptance test.

The initial browser test used an Administrator session. A non-finance user and Guest were denied. See the follow-up below for temporary non-admin and restricted-user tests.

## Tests

- Combined S02–S07 disposable worker suite: 31 tests passed.
- S07 boundary and currency tests plus existing account and reporting unit tests: 24 tests passed.
- `python3 -B -m unittest discover -s tests -v`: 13 passed.
- `PATH=/workspace/.dev-tools/bin:$PATH ./scripts/verify.sh fast`: passed.
- Frappe Semgrep: four changed code files scanned with 44 rules and no findings.

## Remaining work

Add a supported native Desk report and separately test its Excel numeric cells, print preview, and PDF output. Test actual EUR data without changing the existing IRR company or accounting data. Provide an authorized non-admin finance user and a genuinely restricted user in an isolated environment. Run visual tests for the loss, unclosed-profit, omission, overlap, and duplicate cases using isolated data. Decide retained-earnings mapping and account coverage exception policies. Review translation, accessibility, mobile layout, and performance. Do not integrate or release before these checks and product approval.

The combined suite used this command:

```sh
S03_DISPOSABLE_TEST=1 S04_DISPOSABLE_TEST=1 S05_DISPOSABLE_TEST=1 S06_DISPOSABLE_TEST=1 /workspace/.hamers-cloud/bench/env/bin/python - <<'PY'
import frappe, unittest, sys
frappe.init(site='hamers.localhost', sites_path='/workspace/hamers-import-worker/sites')
assert frappe.conf.db_port == 13317
frappe.connect()
names = ['test_s02_native_profit', 'test_s03_fiscal_comparison', 'test_s03_zero_liability', 'test_s03_integration', 'test_s04_coverage_integration', 'test_s05_formula_paths', 'test_s05_formula_integration', 'test_s06_two_sided', 'test_s07_currency_metadata', 'test_s07_preview']
suite = unittest.defaultTestLoader.loadTestsFromNames(['hamers_item_coding.eiva_cfo_reporting.' + n for n in names])
sys.exit(not unittest.TextTestRunner(verbosity=1).run(suite).wasSuccessful())
PY
```

## Follow-up: export, print, and permissions

The preview now has an app-owned Excel download using Frappe `make_xlsx`. It reruns S06 and checks GL Entry export permission. The three-year XLSX was read with openpyxl. Its cells include numeric 51075 and 51275 and visible validation statuses. Strings starting with formula markers are escaped. A guest and a user without report access received HTTP 403.

The app-owned `/s07-print-preview` reruns S06 and checks GL Entry print permission. A browser showed the actual three-year result and a browser-generated PDF contained 51075, 51275, IRR and UNAPPROVED. This is not the native Desk query-report Print Preview or a PDF produced by Frappe's configured PDF endpoint. The latter was tested twice. The configured Chrome path stalled in `frappe/utils/pdf_generator/page.py:add_page_size_css` waiting for CDP `DOM.enable`; the HTTP request timed out after 120 seconds and the worker timed out. The PDF server button is disabled. Browser printing remains available.

A temporary non-admin user with Accounts Manager and System Manager roles ran the 2026 preview and got PASS with assets 51075. The System Manager role is currently required to read Eiva CFO Reporting Settings for S04. An Account user permission caused that user to be rejected before values were returned. Both the synthetic user and user permission were rolled back. Existing permissions did not change. An unsupported `company` parameter was rejected with HTTP 417. This is not an end-to-end browser test of a row-restricted user.

A separate rollback-only synthetic accounting test called the native-backed S06 preview for the 2027 loss and unclosed-profit case. It returned current -200 and unclosed 75, with assets and credit total 51075. GL, Journal Entry, and closing voucher counts were unchanged after rollback and the closing voucher remained submitted. Its actual response was replayed into the browser to check rendering. This replay is not an end-to-end browser calculation.

Actual EUR company tests remain blocked: S02, S03 and S06 restrict the prototype to `S00 Synthetic IRR`. Do not change the company currency to satisfy this test. A separately reviewed synthetic EUR scope and fixture are needed. Native Desk query-report export and print paths, a normal finance user without System Manager, and production integration remain open.

## Update and rollback on the disposable worker

The worker app path is a symlink to this checkout. The new website and Python files use no DocType migration and the JavaScript is an unbundled public asset. After checking for local edits, fetch the feature branch and check out the intended commit in the app checkout. Clear cache for the explicit worker site and restart only its web workers. Verify the app commit and the guarded preview before use. To roll back the export additions, check out `ce1787c` after checking for local changes, clear the same site cache, and restart the same web workers. That commit retains the earlier preview but has no S07 export or print additions. Do not run these commands against a live site without the separate site-specific deployment review.
