# Testing

```bash
./scripts/verify.sh fast
./scripts/verify.sh integration
./scripts/verify.sh full --test-site test_your_app --allow-test-site-mutations
```

Fast runs syntax, Ruff, shell syntax, scaffold, state, skill hashes, security patterns and the upstream harness validator.
Integration imports the app and hooks, checks installed module metadata, then rolls back and destroys the connection.
It reads the configured working site. It does not migrate it or run database tests.
Full also migrates and runs `bench --site TEST_SITE run-tests --app example_app` on the marked test site.
It rejects the working site, missing markers, missing consent and zero-test runs.

Use an existing disposable site or create a temporary one with native Bench tooling.
Do not make an extra permanent bench or use a working site for this purpose.
On the disposable site only, install the app and enable tests with `bench --site TEST_SITE set-config allow_tests true`.
Write this marker inside that disposable site's directory, outside the app repository:

```json
{"app": "example_app", "disposable": true}
```

Marker filename: `.agent-harness-disposable.json`. The test name must match `test_[a-z0-9_]+`.
The operator who writes the marker confirms that the site contains disposable data only.
For working-site migration, run an explicit Bench backup and migrate command after reviewing patches.
Do not treat Ruff, structural tests or ordinary Python tests as Frappe integration coverage.

Add app tests using `from frappe.tests import IntegrationTestCase` on Frappe 16.
The foundation smoke test checks actual installed app/module metadata and Guest permissions through native APIs.
Capture evidence in docs/validation.md. Report unavailable Frappe execution as NOT VERIFIED.

## Prepare a disposable site with native Bench

Run these inside the selected bench environment. The command prompts for database administration credentials.
Choose a new test name and confirm no site with that name exists. Never use --force.

```bash
bench new-site test_example_app --db-type mariadb --install-app example_app
bench --site test_example_app set-config allow_tests true
printf '%s\n' '{"app":"example_app","disposable":true}' > sites/test_example_app/.agent-harness-disposable.json
```

Run the app's full verification from the host after creating the marker.
The observed SQLite bootstrap fails inside Frappe with a duplicate Module Def error. Use MariaDB for the tested workflow.
A separate Linux/WSL2 machine and remote CI execution have not been tested in this run.
