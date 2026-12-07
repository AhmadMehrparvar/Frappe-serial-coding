# Session handoff

Last Updated: 2026-12-07

## Current Objective

Sprint 1 established the framework and existing app baseline. The integration merged into `main` at `de31acb`. This sprint started from `a5c9b3db59ca9f20891cd278686e287bec496297` and changed the tests and guidance.

## Sprint 1 Bench

| Component | Actual version | Tagged source commit |
| --- | --- | --- |
| Frappe | `v16.63.1` | `042b58972f7c9292cbf629e4fbac336d29391195` |
| ERPNext | `v16.62.0` | `76df2a3f07707d8741862b28f2dfa18078763580` |
| Hamers Item Coding | `1.1.0` | Sprint 1 checkout |
| Bench CLI / Python | `5.31.1` / `3.14.10` | |

See [the official release and source evidence](docs/hamers-sprint1-baseline.md). In this workspace, the isolated Bench is `/workspace/hamers-dev/sprint1`. Its marked disposable MariaDB site is `test_hamers_sprint1`.

## Verification evidence

Run the host checks from the repository root. Initialization, the fast verifier, all 13 host tests, and the diff check passed.

```bash
./init.sh
./scripts/verify.sh fast
python3 -B -m unittest discover -s tests -v
git diff --check
```

The version and installed-app checks, read-only smoke check, migration, and all 31 app tests passed. From the isolated Bench, use the commands below. Set `app_repo` to the linked Hamers checkout.

```bash
bench --version
bench version
env/bin/python --version
bench --site test_hamers_sprint1 list-apps
bench_root="$PWD"
(cd sites && "$bench_root/env/bin/python" "$app_repo/scripts/harness/site_smoke.py" \
  test_hamers_sprint1 hamers_item_coding 16.63.1 16.62.0)
bench --site test_hamers_sprint1 migrate
bench --site test_hamers_sprint1 run-tests --module hamers_item_coding.test_item_coding
```

The app suite covers managed Item saves, native Data Import updates, rename and merge guards, and normal allocation past a reservation. The Frappe Semgrep rules at `81a6e3d47a328249e8ddf04c586e493dd5553002` returned zero findings from 27 rules on the changed test file.

```bash
uvx --python 3.12 semgrep scan --metrics off --disable-version-check --error \
  --config "$rules_dir/rules" hamers_item_coding/test_item_coding.py
```

## Blockers and remaining gates

The Sprint 1 disposable-site gate passed. Interactive Desk and HTTP sessions were outside this test run. The guard tests exercised the shared server paths as Administrator. Verify operator permissions and Desk behavior when the controlled operations exist.

For Sprint 2, test the replay of existing historical rows and reservations when their group title changes. The current payload hash includes the original group name. The next operation must preserve that evidence. For Sprint 3, prove the dependency check remains valid when another transaction can add a link.

## Files for the next session

- [Sprint 1 baseline](docs/hamers-sprint1-baseline.md) documents `before_rename`, `after_rename`, the catalog Data fields, live Links, and historical snapshots.
- [Item hooks](hamers_item_coding/item.py), [group hooks](hamers_item_coding/catalog.py), [Series](hamers_item_coding/series.py), and [allocations](hamers_item_coding/allocation.py) contain the app guards and reusable issuance logic.

## Next Session

### Recommended Next Step

Start `feat-010` with the Sprint 2 title correction and its historical replay fixtures. Keep the [Sprint 3 eligibility and allocator plan](docs/hamers-sprint1-baseline.md#sprint-3-item-reclassification) for `feat-011`. Follow [AGENTS.md](AGENTS.md) and check Git before running `./init.sh`.
