# Architecture

`example_app/hooks.py` declares the app and extension points.
The module directory contains standard DocType JSON and Python controllers.
`modules.txt`, module markers, `patches.txt`, templates, config and public assets follow the native scaffold.
`pyproject.toml` packages the app. The harness does not rename or replace Python packages.

Create DocTypes in developer mode using Frappe on a disposable development site.
Commit the generated JSON and controller files together. Put validation in controller methods.
Expose server APIs with typed parameters, restricted methods and explicit server-side permission checks.
Use `frappe.get_list` for permission-aware listings. Check permissions before reading or changing a document.
Use the ORM or query builder. Check the installed API's permission defaults.
Use `frappe.enqueue` for background jobs. Schedule after commit when jobs depend on newly written records.
Keep repeatable work idempotent. Version fixtures and ordered patches rather than making undocumented database edits.

The harness has five subsystems: instructions, persistent state, verification, scope control and session lifecycle.
Root instructions route to docs and local skills. Feature dependencies limit scope.
Progress and handoff files persist results. The verification scripts provide executable evidence.
Environment-specific adapters run Bench in FM containers or a native bench. No credentials enter project configuration.
