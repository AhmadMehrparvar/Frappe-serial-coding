# Frappe Agent Harness

A reusable starter for agent-assisted Frappe app development. It creates a standard app with Bench and adds local skills,
persistent feature state, verification gates and session handoff. It adds no business functionality.

## Requirements and supported versions

Use Linux or WSL2 with Bash, Git, Python 3.12+, Node 20+ and access to an existing Frappe environment.
For FM, install Frappe Manager and Docker CLI. For native Bench, install Bench in its normal environment.
The tested framework version is Frappe 16.56.0, branch version-16, with bench Python 3.14.2 and Node 24.11.0.
The scaffold prompt adapter supports Frappe 16 only. FM 0.19.0 uses the discovered Docker transport.
Other versions and remote Docker hosts require separate validation. The FM adapter expects a local bind-mounted workspace.

## First-time setup

Clone or copy this repository outside managed benches. No remote is configured by this starter.
Run these commands from the repository:

```bash
python3 -m venv .venv
.venv/bin/pip install -r requirements-dev.txt
export PATH="$PWD/.venv/bin:$PATH"
./scripts/setup-skills.sh
./init.sh
python3 -B -m unittest discover -s tests -v
```

Eight inspected skills are included locally. Setup checks their pinned hashes offline.
Restore missing trees with `./scripts/setup-skills.sh --restore`.
See [skills](docs/skills.md) for revisions, update procedures and the FM adaptation of upstream Pilot examples.
The Studio skill is pinned to the Frappe 16.60.2 source release. It does not mean the harness's older tested Frappe 16.56.0 environment supports Studio.

## Create each new app

Create a bench only if you do not already have one. FM owns that operation:

```bash
fm create example-bench.localhost
```

Discover the actual site with `fm shell example-bench.localhost -c 'ls sites'`.
Do not assume the bench and site names match. Then run this from the starter repository:

```bash
./scripts/bootstrap-new-app.sh \
  --manager fm \
  --bench-name example-bench.localhost \
  --site-name example-site.localhost \
  --app-name example_app \
  --app-title "Example App" \
  --dry-run
```

Replace both names with those you discovered. Remove `--dry-run` to create the app, back up, install it,
format the newly created package, apply the harness, verify local skills, and run fast and real-site read-only checks.
Open the reported app directory in Codex and read AGENTS.md. Project-local skills load on the next turn.

For a native Bench:

```bash
./scripts/bootstrap-new-app.sh \
  --manager bench --bench-path "$HOME/your-bench" \
  --bench-name your-bench --site-name example-site.localhost \
  --app-name example_app --app-title "Example App"
```

The native absolute bench path stays in ignored local configuration. All package files come from native Frappe scaffolding.
Metadata defaults are Development Team, dev@example.invalid and MIT. They are development placeholders, not personal details.
Review publisher, email, license and Python compatibility before distribution.

## Apply to an existing scaffold

```bash
./scripts/apply-harness.sh --target /path/to/bench/apps/example_app \
  --manager fm --bench-name example-bench.localhost --site-name example-site.localhost \
  --app-name example_app --app-title "Example App"
```

Existing files that differ cause a nonzero exit before copying. Identical files and existing session state survive a retry.
The overlay does not overwrite the scaffold README. It supplies README.harness.md for app-specific instructions.
No working-site migration runs implicitly during bootstrap. Install-app performs initial framework synchronization.
Run a reviewed migration separately with a native backup first. See [FM workflow](docs/frappe-manager.md).

## Architecture and verification

- Instructions: AGENTS.md routes to docs and `.agents/skills`.
- Studio workflow: `docs/studio-development.md` records app types, source rules, and verification.
- Persistent state: feature_list.json, progress.md and session-handoff.md.
- Verification: init.sh and scripts/verify.sh with fast, integration and full modes.
- Scope: acceptance criteria, dependencies and one active feature.
- Lifecycle: startup checks and a documented end-of-session handoff.

`templates/` contains the app overlay. `scripts/harness/` contains the adapters and CLI implementations.
The starter's fast check and CI validate the harness. Run integration/full modes from a generated app:

```bash
./scripts/verify.sh fast
./scripts/verify.sh integration
./scripts/verify.sh full --test-site test_example_app --allow-test-site-mutations
```

Full mode needs a marked disposable site. It never runs tests or migration on the configured working site.
See [testing](docs/testing.md) for preparation. See [validation](docs/validation.md) for actual results and limits.
A structural score cannot establish app behavior. No Frappe test is replaced with ordinary pytest.

## Resume and troubleshoot

Read AGENTS.md, the implementation plan, progress, handoff and features. Inspect Git status and run ./init.sh.
Continue one eligible feature. Record commands and results before marking it verified.
Update progress and handoff when stopping, including the next action and any blocked checks.

If FM shell reports a services-key error, use the adapter's discovered Docker transport. Do not modify FM core.
If discovery finds no workspace, start the correct bench and check local Docker access.
If Ruff is missing, activate the host virtual environment. Frappe imports run inside the bench, not that environment.
If files conflict, review them and merge manually. Bootstrap never uses a force overwrite.
If a stale bootstrap lock remains after a killed process, confirm no bootstrap runs, then remove only that empty lock directory.
If creation stopped before Bench registered the package, repair the editable installation with native Bench tooling before retrying.
If no disposable site is available, report full validation as NOT VERIFIED and continue safe checks.
If a skill hash differs, review the change. The installer deliberately refuses to overwrite it.
