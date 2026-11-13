# Security

Preserve server-side document permissions. Whitelisted endpoints need input validation and authorization.
Do not use permission bypasses to solve UI or integration failures. Trace the real permission decision.
Avoid raw SQL and manual transaction boundaries. Validate filters and parameter types at trust boundaries.
Never enable guest access, disable CSRF or expose secrets for development convenience.
Store future service credentials with native password fields and company-controlled configuration.

Do not track site configuration, database backups, runtime logs or local environment files.
The fast security scan flags sensitive app code patterns. It is a review gate, not a full audit.
Scan changed Python with official Frappe Semgrep rules for deeper checks. See docs/skills.md.
Review with frappe-code-review. Use deep-app-audit only when explicitly requested.

Back up before an authorized working-site migration. The automated full mode only migrates a marked disposable site.
Do not delete a site, app, database or user data as part of cleanup.
The scripts execute no remote shell installers. Review skills before applying updates.
