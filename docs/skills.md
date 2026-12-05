# Skills

Eight skills are vendored in `.agents/skills`. `skills.lock.json` pins repository revisions and whole-tree SHA256 hashes.
The bootstrap copies these inspected trees. `./scripts/setup-skills.sh` verifies every installed tree without network access.
Use `./scripts/setup-skills.sh --restore` to fetch missing skills at the pinned revisions.
The installer refuses modified trees. Review changes before replacing a skill or changing a lock entry.

Sources:

- https://github.com/frappe/frappe: studio-app-building.
- https://github.com/frappe/skills: frappe-app-dev, frappe-code-review, code-style, technical-writing, deep-app-audit, ship-it.
- https://github.com/walkinglabs/learn-harness-engineering: harness-creator.

The initial installation used skills CLI 1.8.1 with `--agent codex --copy --yes` from inspected pinned checkouts.
No global skills are required. Codex discovers project-local skills on the next turn after installation.
The CLI's temporary local-path lock was replaced by the portable SHA-pinned `skills.lock.json`.

The upstream app-dev skill uses Pilot. This harness uses the user's chosen FM/Bench environment instead.
Preserve its framework guidance but translate execution commands through the environment adapter.
Do not copy its examples that weaken security settings. Site tests belong on disposable sites.
Deep audit and ship-it are explicitly invoked workflows. Their installation does not invoke agents, publishing or external messages.
UI design is not installed because this foundation adds no UI. Add it when actual UI work starts.

Harness-creator's generator created the original five artifacts. The overlay adds Frappe guidance and stronger state checks.
Its feature shape is retained with explicit acceptance_criteria and verification_method fields.
Its upstream states map as follows: not-started to pending, in-progress to in_progress, done to verified.
This extension meets the required state vocabulary. The upstream schema remains unchanged in the vendored skill.
The custom state validator enforces evidence, dependencies, cycles and a single active feature.

To update skills, inspect upstream changes at a chosen commit in a temporary checkout.
Update the reviewed tree, revision and content hash together, then rerun fast checks and the upstream validator.
Do not run an unpinned bulk updater in CI.
For a changed-code scan, inspect and pin https://github.com/frappe/semgrep-rules, then run:

```bash
semgrep scan --config /path/to/pinned-rules/rules path/to/changed.py
```

The pattern gate does not replace this scan. Store exact revision and results with the verification evidence.

The skills CLI omitted harness-creator's upstream metadata.json. That file was restored unchanged from the pinned source.
The lock covers each complete upstream skill tree. The original seven-skill restore passed at foundation delivery. The Studio skill was added from the inspected Frappe 16.60.2 source at commit `2df0425571ebbaed878eabc3edc5b7e7c3327ae0`; its whole-tree hash is `401932979ff6b4c20e1302eda79cdddb38070ae279cd6c87e081b0b38c4390fe`.

The Studio skill is mandatory for Studio App and Studio Page work. Use `frappe-app-dev` for framework APIs and testing, `frappe-code-review` for security and correctness review, and `harness-creator` when changing harness artifacts. `ui-design` remains optional and is not vendored. Do not apply Studio guidance to ordinary Desk or Vue tasks.

## Hamers Item Coding workflow

Use `frappe-app-dev` and `frappe-code-review` for DocTypes, imports, permissions, and transactions.
Use `code-style` for changes and `technical-writing` for guides.
Use `harness-creator` when changing verification or handoff state.
Studio, deep audit, and shipping skills are available for their own workflows.
Keep the generic overlay and its eight skill pins together so a new scaffold can use it independently.
