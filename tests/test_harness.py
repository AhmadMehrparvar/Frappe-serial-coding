"""Failure-boundary tests for the host-side harness, without a Frappe database."""

import argparse
import contextlib
import io
import sys
import tempfile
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
from verify import full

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


def snapshot(root):
	return {str(path.relative_to(root)): path.read_bytes() for path in root.rglob("*") if path.is_file()}


if __name__ == "__main__":
	unittest.main()
