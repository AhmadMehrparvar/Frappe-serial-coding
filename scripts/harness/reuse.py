"""Test a clean starter copy against an independently Bench-scaffolded app."""

import argparse
import shutil
import tempfile
from pathlib import Path

from common import ROOT, format_scaffold, load, run


def main():
	parser = argparse.ArgumentParser(description=__doc__)
	parser.add_argument("--scaffold-root", required=True, type=Path)
	args = parser.parse_args()
	with tempfile.TemporaryDirectory(prefix="frappe-reuse-") as temporary:
		clean = Path(temporary) / "frappe-agent-harness"
		shutil.copytree(
			ROOT,
			clean,
			ignore=shutil.ignore_patterns(
				".git",
				".venv",
				"__pycache__",
				".ruff_cache",
				"reports",
				"local.json",
			),
		)
		target = Path(temporary) / "library_tools"
		shutil.copytree(args.scaffold_root, target, ignore=shutil.ignore_patterns(".git", "__pycache__"))
		package = target / "library_tools"
		if not (package / "hooks.py").is_file():
			raise ValueError("Supply a real Bench make-app scaffold for library_tools, not a renamed package")
		format_scaffold(target, "library_tools")
		arguments = [
			str(clean / "scripts/apply-harness.sh"),
			"--target",
			str(target),
			"--manager",
			"fm",
			"--bench-name",
			"library-bench.localhost",
			"--site-name",
			"library-site.localhost",
			"--app-name",
			"library_tools",
			"--app-title",
			"Library Tools",
		]
		run(arguments)
		run(arguments)
		run([str(target / "scripts/setup-skills.sh")])
		run([str(target / "scripts/verify.sh"), "fast"])
		config = load(target / ".harness/project.json")
		if config["app_name"] != "library_tools" or config["site_name"] == config["bench_name"]:
			raise ValueError("Configuration substitution failed")
		for relative in ["AGENTS.md", "feature_list.json", "progress.md", "session-handoff.md"]:
			text = (target / relative).read_text()
			if "@@" in text:
				raise ValueError("Unresolved template field")
		# Corrupt state to prove generated verification exits nonzero.
		(target / "feature_list.json").write_text('{"features": []}')
		import subprocess

		result = subprocess.run([str(target / "scripts/verify.sh"), "fast"], capture_output=True, text=True)
		if result.returncode == 0:
			raise ValueError("Generated verifier accepted invalid feature state")
		print(
			"PASS: clean-copy reuse, independent identity, skill hashes, state, idempotency and failure exit"
		)


if __name__ == "__main__":
	main()
