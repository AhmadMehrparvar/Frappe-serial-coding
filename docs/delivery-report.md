# Delivery report

The starter is a separate Git repository outside managed bench directories.
Read README.md for first-time setup and each subsequent app bootstrap.
Read docs/validation.md for the full acceptance table and actual test evidence.
Read docs/skills.md and skills.lock.json for skill sources, commits and integrity hashes.

## Starter directory structure

```text
frappe-agent-harness/
  AGENTS.md
  README.md
  feature_list.json
  progress.md
  session-handoff.md
  init.sh
  skills.lock.json
  requirements-dev.txt
  ruff.toml
  .agents/skills/               # eight complete pinned skills
  .harness/feature-list.schema.json
  .github/workflows/ci.yml
  docs/                       # plan, architecture, development, security, testing, skills, evidence
  scripts/
    bootstrap-new-app.sh
    apply-harness.sh
    setup-skills.sh
    test-reuse.sh
    verify.sh
    harness/                  # environment, bootstrap, overlay, state, skills, verification
  templates/                  # generic app instructions, state, config and docs
  tests/test_harness.py        # eight host tests
```

A generated app keeps its native scaffold and adds the harness runtime, local skills and two Frappe smoke tests.
It does not copy the starter's bootstrap/apply commands because those belong in this separate reusable repository.
No remotes, pushes or external publishing were configured. Delivery commit identifiers and final Git status are reported in chat.

## Studio support added 2026-11-21

The harness now includes the pinned Frappe Studio skill, separate Desk/Studio/Vue routing, and Studio development guidance in the root and generated-app template. The fast verifier and host tests passed. This adds instructions and skill files only. It does not add Studio runtime support to older Framework releases. See `docs/studio-development.md` and `docs/validation.md`.
