# Foundation smoke test

The overlay creates `tests/test_foundation.py` inside the real app package.
The source template is `scripts/harness/smoke_test.py.in`. It sets the app identity without renaming a package.
Two native Frappe IntegrationTestCase methods check installed module metadata and Guest write permissions.
Run them with the Bench test runner on a disposable site. They add no application behavior.
