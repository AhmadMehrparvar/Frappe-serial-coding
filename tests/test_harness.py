"""Failure-boundary tests for the host-side harness, without a Frappe database."""

import argparse
import contextlib
import io
import sys
import tempfile
import types
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts/harness"))

from apply import apply
from bootstrap import main as bootstrap_main
from bootstrap import validate
from common import load, save
from skills import check as check_skills
from state import check as check_state
from verify import full, security

CONFIG = {
	"app_name": "sample_tools",
	"app_title": "Sample Tools",
	"bench_name": "sample-bench.localhost",
	"site_name": "different-site.localhost",
	"manager": "fm",
}


class HarnessTests(unittest.TestCase):
	def setUp(self):
		self.temporary = tempfile.TemporaryDirectory(prefix="frappe-harness-test-")
		self.target = Path(self.temporary.name) / "sample_tools"
		package = self.target / "sample_tools"
		package.mkdir(parents=True)
		# Contract fixture only. Independent real scaffolding is tested by test-reuse.sh.
		(package / "hooks.py").write_text('app_name = "sample_tools"\napp_title = "Sample Tools"\n')
		(self.target / "pyproject.toml").write_text('[project]\nname = "sample_tools"\n')
		self.addCleanup(self.temporary.cleanup)

	def apply(self):
		with contextlib.redirect_stdout(io.StringIO()):
			apply(self.target, CONFIG)

	def test_apply_is_idempotent_and_preserves_session_state(self):
		self.apply()
		progress = self.target / "progress.md"
		progress.write_text("User session state\n")
		before = snapshot(self.target)
		self.apply()
		self.assertEqual(snapshot(self.target), before)
		self.assertEqual(load(self.target / ".harness/project.json")["site_name"], "different-site.localhost")
		self.assertTrue((self.target / "sample_tools/tests/test_foundation.py").is_file())
		self.assertFalse((self.target / "scripts/bootstrap-new-app.sh").exists())
		self.assertTrue((self.target / ".agents/skills/studio-app-building/SKILL.md").is_file())
		self.assertTrue((self.target / "docs/studio-development.md").is_file())
		self.assertIn("Frontend and Studio routing", (self.target / "AGENTS.md").read_text())
		check_skills(self.target)
		check_state(self.target)

	def test_new_project_starts_with_independent_state_and_commit_rules(self):
		self.apply()
		features = load(self.target / "feature_list.json")["features"]
		self.assertEqual([feature["id"] for feature in features], ["feat-001"])
		self.assertEqual(features[0]["status"], "pending")
		self.assertEqual(features[0]["evidence"], "")
		progress = (self.target / "progress.md").read_text()
		handoff = (self.target / "session-handoff.md").read_text()
		self.assertIn("Foundation verification is pending", progress)
		self.assertIn("Verify the `sample_tools` foundation", handoff)
		self.assertNotIn("feat-006", progress + handoff)
		instructions = (self.target / "AGENTS.md").read_text()
		self.assertIn("Local commits are pre-authorized", instructions)
		self.assertNotIn("Commit only when authorized", instructions)

	def test_root_instructions_remain_concise(self):
		root_instructions = Path(__file__).resolve().parents[1] / "AGENTS.md"
		lines = root_instructions.read_text().splitlines()
		self.assertGreaterEqual(len(lines), 40)
		self.assertLessEqual(len(lines), 60)

	def test_conflict_fails_before_any_file_is_written(self):
		(self.target / "AGENTS.md").write_text("Existing user instructions\n")
		before = snapshot(self.target)
		with self.assertRaisesRegex(ValueError, "Existing file differs"):
			self.apply()
		self.assertEqual(snapshot(self.target), before)

	def test_parent_symlink_cannot_escape_target(self):
		outside = Path(self.temporary.name) / "outside"
		outside.mkdir()
		(self.target / ".agents").symlink_to(outside, target_is_directory=True)
		with self.assertRaisesRegex(ValueError, "symlink"):
			self.apply()
		self.assertEqual(list(outside.iterdir()), [])

	def test_modified_skill_is_rejected_without_overwrite(self):
		self.apply()
		skill = self.target / ".agents/skills/code-style/SKILL.md"
		skill.write_text("User edited skill\n")
		with self.assertRaisesRegex(ValueError, "Missing or modified"):
			check_skills(self.target)
		self.assertEqual(skill.read_text(), "User edited skill\n")

	def test_unproven_verified_feature_and_cycles_are_rejected(self):
		self.apply()
		path = self.target / "feature_list.json"
		features = load(path)
		features["features"][0]["status"] = "verified"
		save(path, features)
		with self.assertRaisesRegex(ValueError, "require evidence"):
			check_state(self.target)
		features["features"][0]["status"] = "pending"
		features["features"][0]["dependencies"] = ["feat-001"]
		save(path, features)
		with self.assertRaisesRegex(ValueError, "self dependency"):
			check_state(self.target)

	def test_full_rejects_working_site_and_missing_marker_before_mutation(self):
		environment = Mock(host_bench=Path(self.temporary.name))
		args = argparse.Namespace(test_site=CONFIG["site_name"], allow_test_site_mutations=True)
		with self.assertRaisesRegex(ValueError, "separate"):
			full(environment, CONFIG, args)
		args.test_site = "test_disposable"
		with self.assertRaisesRegex(ValueError, "marker"):
			full(environment, CONFIG, args)
		environment.site.assert_not_called()

	def test_full_rejects_marker_with_working_database(self):
		bench = Path(self.temporary.name)
		working = bench / "sites" / CONFIG["site_name"]
		disposable = bench / "sites/test_disposable"
		save(working / "site_config.json", {"db_name": "same_database"})
		save(disposable / "site_config.json", {"db_name": "same_database"})
		save(disposable / ".agent-harness-disposable.json", {"app": CONFIG["app_name"], "disposable": True})
		environment = Mock(host_bench=bench)
		args = argparse.Namespace(test_site=disposable.name, allow_test_site_mutations=True)
		with self.assertRaisesRegex(ValueError, "separate database"):
			full(environment, CONFIG, args)
		environment.site.assert_not_called()

	def test_invalid_arguments_are_rejected_before_environment_access(self):
		for app in ["../escape", "frappe", "class", "bad-name"]:
			args = argparse.Namespace(**(CONFIG | {"app_name": app}), bench_path=None)
			with self.assertRaises(ValueError):
				validate(args)

	def test_dry_run_discovers_but_never_mutates(self):
		environment = Mock(host_bench=Path(self.temporary.name))
		environment.python.return_value.stdout = "16.56.0\n"
		argv = [
			"bootstrap",
			"--app-name",
			"sample_tools",
			"--app-title",
			"Sample Tools",
			"--bench-name",
			"sample-bench.localhost",
			"--site-name",
			"different-site.localhost",
			"--dry-run",
		]
		before = snapshot(Path(self.temporary.name))
		with (
			patch("bootstrap.Environment", return_value=environment),
			patch("bootstrap.formatter", return_value="ruff"),
			patch.object(sys, "argv", argv),
		):
			with contextlib.redirect_stdout(io.StringIO()):
				bootstrap_main()
		environment.site.assert_not_called()
		environment.execute.assert_not_called()
		self.assertEqual(snapshot(Path(self.temporary.name)), before)

	def test_static_policy_allows_only_the_reviewed_test_savepoint(self):
		app = self.target / "hamers_item_coding"
		app.mkdir()
		test_file = app / "test_item_coding.py"
		test_file.write_text(
			"def test_late_insert_failure_rolls_back_the_series():\n"
			"    frappe.db.savepoint('failed_item_insert')\n"
			"    frappe.db.rollback(save_point='failed_item_insert')\n"
		)
		security(app)
		with test_file.open("a") as output:
			output.write("    frappe.db.rollback()\n")
		with self.assertRaisesRegex(ValueError, "Security-sensitive"):
			security(app)
		test_file.unlink()
		finance_dir = app / "eiva_cfo_reporting"
		finance_dir.mkdir()
		finance_test = finance_dir / "test_s08_permissions.py"
		finance_test.write_text(
			"def test_finance_and_restriction_boundaries():\n"
			"    frappe.db.savepoint('s08_roles')\n"
			"    frappe.db.rollback(save_point='s08_roles')\n"
		)
		security(app)
		with finance_test.open("a") as output:
			output.write("    frappe.db.rollback()\n")
		with self.assertRaisesRegex(ValueError, "Security-sensitive"):
			security(app)
		finance_test.unlink()
		(app / "production.py").write_text("frappe.db.rollback(save_point='failed_item_insert')\n")
		with self.assertRaisesRegex(ValueError, "Security-sensitive"):
			security(app)

	def test_site_smoke_uses_installed_metadata_without_package_version(self):
		root = Path(__file__).resolve().parents[1]
		smoke = root / "scripts/harness/site_smoke.py"
		bench = Path(self.temporary.name)
		app = CONFIG["app_name"]
		package = types.ModuleType(app)
		package.__file__ = str(bench / "apps" / app / app / "__init__.py")
		hooks = types.SimpleNamespace(app_name=app, app_title=CONFIG["app_title"])
		frappe = Mock(__version__="16.61.0")
		frappe.get_installed_apps.return_value = [app, "erpnext"]
		frappe.get_hooks.return_value = [app]
		frappe.db.exists.return_value = True
		erpnext = types.SimpleNamespace(__version__="16.61.0")
		output = io.StringIO()
		with (
			patch.dict(
				sys.modules, {"frappe": frappe, app: package, app + ".hooks": hooks, "erpnext": erpnext}
			),
			patch.object(sys, "argv", [str(smoke), "site", app, "16.61.0", "16.61.0"]),
			patch("pathlib.Path.cwd", return_value=bench / "sites"),
			patch("importlib.metadata.version", return_value="1.1.0") as metadata,
			contextlib.redirect_stdout(output),
		):
			exec(compile(smoke.read_text(), str(smoke), "exec"), {})
		metadata.assert_called_once_with(app)
		self.assertIn('"app_version": "1.1.0"', output.getvalue())


def snapshot(root):
	return {str(path.relative_to(root)): path.read_bytes() for path in root.rglob("*") if path.is_file()}


if __name__ == "__main__":
	unittest.main()
