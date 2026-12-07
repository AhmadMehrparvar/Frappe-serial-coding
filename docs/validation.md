# Historical Harness validation evidence

This report records the reusable foundation checked on 2026-11-13 and the later Studio follow-up. See [Hamers development](hamers-development.md) for the combined app results.

## Results

| Check | Actual result |
| --- | --- |
| Starter and generated-app fast verification | PASS: syntax, shell syntax, Ruff lint/format, state, dependencies, skills and structural validator |
| Upstream harness-creator validator | PASS: 100/100 in both repositories and independently generated app |
| Five subsystem scores | Instructions 5/5, state 5/5, verification 5/5, scope 5/5, lifecycle 5/5 |
| Host harness unit tests | PASS: 8 tests via python3 -B -m unittest discover -s tests -v |
| Clean-copy reuse | PASS: native Bench make-app produced Library Tools in a temporary workspace, then overlay and fast checks passed |
| Apply idempotency | PASS: applying twice preserves generated files and session state |
| Refusal gates | PASS: conflicting files, parent symlinks, modified skills, invalid state, invalid arguments and unsafe test-site selection |
| Fresh network skill restore | PASS: all seven complete upstream skill trees fetched at pinned commits and hashes matched |
| End-to-end bootstrap | PASS: separate probe app created with bench new-app, installed on disposable MariaDB site, and verified |
| Bootstrap retry | PASS: rerunning the same command succeeded without overwrites or duplicate installation |
| Working-site integration | PASS: imports from the selected bench, hooks resolved by Frappe, installed app and module metadata |
| Native Bench adapter | PASS: read-only integration within the existing container, using native Bench mode |
| Disposable-site full verification | PASS: migration and 2 real Frappe IntegrationTestCase tests, OK, 0.219 seconds on final run |
| Official Frappe Semgrep rules | PASS: 37 Python rules, 7 app Python files, 0 findings |
| Core source status | PASS: Frappe working tree remained clean |
| Portability and cleanup | PASS: generic content has no first-app identifiers or owner home paths, no broken symlinks or nested repositories |
| Known-credential scan | PASS: inspected site/manager/database secrets absent from project source files |
| Disposable resources | PASS: temporary sites and probe app removed with native Bench tools; original working site and target app preserved |

The Semgrep rules revision was `81a6e3d47a328249e8ddf04c586e493dd5553002` from https://github.com/frappe/semgrep-rules.
The scan used Semgrep 1.185.0. Ruff was 0.15.6. Skill revisions are in skills.lock.json.
The app adds two tests: installed hooks/module metadata and native denial of Guest write access to Module Def.
No business features or external LMS calls were added.

## Exact repeatable commands

From the starter, with requirements-dev.txt installed and Ruff on PATH:

```bash
./scripts/verify.sh fast
python3 -B -m unittest discover -s tests -v
./scripts/setup-skills.sh
```

Independent scaffolding was created by native `bench make-app TEMP_DEST library_tools --no-git` inside the existing bench.
The reuse command then ran against that real scaffold:

```bash
./scripts/test-reuse.sh --scaffold-root TEMP_DEST/library_tools
```

From a generated app, integration and full validation ran with:

```bash
./scripts/verify.sh integration
./scripts/verify.sh full --test-site "$TEST_SITE" --allow-test-site-mutations
```

The disposable test site was newly created, marked and configured for tests. It has now been removed.
See [reusable harness tools](reusable-harness.md) for generated-app verification.
Do not point full mode at a working site.

## Limits and failures preserved

- FAIL: experimental Frappe SQLite new-site initialization hit a duplicate Module Def error. No core fix was attempted.
- PASS alternative: a fresh disposable MariaDB site supported app installation, migration and real tests.
- NOT VERIFIED: Frappe majors other than 16. The scaffold adapter rejects them.
- NOT VERIFIED: a separate Linux/WSL2 host, remote Docker mounts, or remote GitHub Actions execution.
- CI defines executable static checks. Database checks ran locally through the real Frappe test runner.
- The structural score is not evidence of future app behavior or agent effectiveness across representative sessions.
- No remote repository was configured. No publishing or push occurred.

## Final acceptance

| Requirement | Status |
| --- | --- |
| Existing Frappe Manager environment inspected | PASS |
| Correct bench and site discovered | PASS |
| Target app created with native scaffolding | PASS |
| App installed on intended site | PASS |
| App imports successfully | PASS |
| Hooks and framework structure confirmed | PASS |
| Official Frappe skills installed locally | PASS |
| harness-creator installed locally | PASS |
| AGENTS.md implemented | PASS |
| Persistent feature tracking implemented | PASS |
| Progress and session handoff implemented | PASS |
| Verification scripts implemented and tested | PASS |
| Frappe-specific rules included | PASS |
| Reusable harness repository created | PASS |
| Generic bootstrap workflow implemented | PASS |
| Independent reusability checks performed | PASS |
| App-specific paths absent from generic templates | PASS |
| No secrets tracked or committed | PASS |
| Existing sites and user data preserved | PASS |
| Documentation completed | PASS |

## Review

The frappe-code-review checklist was applied to permission, transaction, filesystem and retry boundaries.
No permission bypass or raw SQL was introduced. Working-site smoke checks roll back and destroy their connection.
Docker discovery precedes mutation. There is no mutating-command fallback retry.
The overlay preflights file conflicts and symlink escapes. Bootstrap locks each app creation.
Only a new native scaffold is formatted automatically. Existing source is never reformatted during bootstrap retries.
Skill updates require reviewed commit and hash changes. Ordinary checks do not access remote skill repositories.


## 2026-11-21 Studio harness integration

| Check | Actual result |
| --- | --- |
| Official Studio skill source | PASS: Frappe 16.60.2 commit `2df0425571ebbaed878eabc3edc5b7e7c3327ae0`; independent fetch matched whole-tree SHA256 `401932979ff6b4c20e1302eda79cdddb38070ae279cd6c87e081b0b38c4390fe` |
| `./scripts/setup-skills.sh --restore` | PASS: 8 pinned local skills |
| `./scripts/verify.sh fast` | PASS: 100/100 structural checks, 6 features, 8 skills |
| `python3 -B -m unittest discover -s tests -v` | PASS: 8/8 host tests, including Studio content in generated overlays |

No Frappe site-backed Studio runtime test ran. The harness foundation was tested on Frappe 16.56.0, which does not establish Studio behavior for the pinned 16.60.2 release.
