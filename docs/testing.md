# Testing Hamers Item Coding

## Automatic host checks

The [GitHub Actions workflow](../.github/workflows/ci.yml) runs on pushes and pull requests using Python 3.12 and Node 24. It installs the pinned host tools and runs:

```bash
./scripts/verify.sh fast
python -B -m unittest discover -s tests -v
```

Fast verification checks Harness lint and formatting, shell and app syntax, app structure and static policy, feature state, and skill pins.
Host unit tests exercise Harness behavior without a Frappe database.

Run the finance projection and access tests with the Bench Python, which has the app package installed:

```bash
"$FRAPPE_BENCH/env/bin/python" -B -m unittest \
  hamers_item_coding.eiva_cfo_reporting.test_semantic_levels \
  hamers_item_coding.eiva_cfo_reporting.test_desktop_trial_balance \
  hamers_item_coding.eiva_cfo_reporting.test_activity -v
```

These tests cover balance projection and early access denial. Verify migration, report execution and CSV on a marked test site. Use an Accounts Manager or Auditor with full ledger access. Compare one mapped row, an uncovered row and the posting-account total with native Trial Balance. Switch reporting off and retry the report and export.

## Manual app verification gate

The tracked integration gate uses a linked Bench on Frappe and ERPNext v16.61.0. Prepare it using [Hamers development](hamers-development.md).
From this repository, run:

```bash
./scripts/verify.sh integration
./scripts/verify.sh full --test-site test_hamers_integration --allow-test-site-mutations
```

Integration checks the linked app, versions, hooks, and installed module metadata on the configured working site.
Full also migrates the marked disposable site and runs the `hamers_item_coding.test_item_coding` module.
The disposable site must have its own site configuration and database, a matching marker, and tests enabled.

For a sprint pinned to a different stable pair, use the exact pair and commands in the [session handoff](../session-handoff.md). Run the read-only smoke check, migration, and app tests on its marked disposable site.

For changes to Desk behavior, exercise the affected path in Desk and record the role and result.
Record the commands, versions, and results in the handoff or PR. If a check cannot run, report the missing prerequisite and keep the result unverified.
GitHub Actions does not run the Bench, database, or Desk checks.
