"""Apply the generic overlay to a real Bench-scaffolded app without overwrites."""

import argparse
import json
import re
from pathlib import Path

from common import ROOT, load, run, save, validate_config


def apply(target, config):
	validate_config(config)
	target = Path(target).resolve()
	app = config["app_name"]
	if not re.fullmatch(r"[a-z][a-z0-9_]*", app):
		raise ValueError("Invalid Python package name")
	if not (target / app / "hooks.py").is_file() or not (target / "pyproject.toml").is_file():
		raise ValueError("Target must be an existing Bench-scaffolded Frappe app")
	config_path = target / ".harness/project.json"
	if config_path.exists() and load(config_path) != config:
		raise ValueError("Existing harness configuration differs. Refusing overwrite.")
	files = {}
	for folder in ["scripts", ".agents", ".github", "docs/third-party"]:
		for source in (ROOT / folder).rglob("*"):
			if source.name in {
				"bootstrap.py",
				"apply.py",
				"bootstrap-new-app.sh",
				"apply-harness.sh",
				"test-reuse.sh",
				"reuse.py",
			}:
				continue
			if source.is_file() and "__pycache__" not in source.parts:
				files[source.relative_to(ROOT)] = source.read_bytes()
	for name in ["skills.lock.json", "requirements-dev.txt", "ruff.toml", "init.sh"]:
		files[Path(name)] = (ROOT / name).read_bytes()
	for source in (ROOT / "templates").rglob("*"):
		if source.is_file():
			relative = source.relative_to(ROOT / "templates")
			if relative.suffix == ".in":
				relative = relative.with_suffix("")
			text = source.read_text()
			for key, value in config.items():
				text = text.replace("@@" + key.upper() + "@@", str(value))
			if "@@" in text:
				raise ValueError(f"Unresolved template field: {relative}")
			files[relative] = text.encode()
	files[Path(app) / "tests/__init__.py"] = b""
	files[Path(app) / "tests/test_foundation.py"] = (
		(ROOT / "scripts/harness/smoke_test.py.in").read_text().replace("@@APP_NAME@@", app).encode()
	)
	files[Path(".harness/project.json")] = (json.dumps(config, indent=2) + "\n").encode()
	# Existing session state belongs to the project and must survive a retry.
	mutable = {Path(name) for name in ["feature_list.json", "progress.md", "session-handoff.md"]}
	for relative, content in files.items():
		destination = target / relative
		if not destination.resolve().is_relative_to(target) or destination.is_symlink():
			raise ValueError(f"Refusing symlink destination: {relative}")
		if destination.exists() and destination.read_bytes() != content:
			if config_path.exists() and relative in mutable:
				continue
			raise ValueError(f"Existing file differs: {relative}. No files changed.")
	if (target / ".gitignore").is_symlink():
		raise ValueError("Refusing symlink .gitignore")
	# Run the upstream generator before customizing the files it created in a scratch directory.
	# This preserves its no-overwrite contract and leaves user files untouched on a failed preflight.
	import tempfile

	with tempfile.TemporaryDirectory(prefix="frappe-harness-generator-") as temporary:
		run(
			[
				"node",
				str(ROOT / ".agents/skills/harness-creator/scripts/create-harness.mjs"),
				"--target",
				temporary,
				"--commands",
				"./scripts/verify.sh fast",
			]
		)
		for name in ["AGENTS.md", "feature_list.json", "progress.md", "session-handoff.md", "init.sh"]:
			if not (Path(temporary) / name).exists():
				raise ValueError("Upstream generator did not create expected artifacts")
	for relative, content in files.items():
		destination = target / relative
		if destination.exists():
			continue
		destination.parent.mkdir(parents=True, exist_ok=True)
		destination.write_bytes(content)
		if relative.suffix == ".sh":
			destination.chmod(0o755)
	# Preserve the scaffold ignore rules, adding only absent harness entries.
	ignore = target / ".gitignore"
	if ignore.is_symlink():
		raise ValueError("Refusing symlink .gitignore")
	existing = ignore.read_text() if ignore.exists() else ""
	missing = [
		line
		for line in (ROOT / ".gitignore").read_text().splitlines()
		if line and line not in existing.splitlines()
	]
	if missing:
		ignore.write_text(existing.rstrip() + "\n\n# Agent harness\n" + "\n".join(missing) + "\n")
	save(config_path, config)
	print(f"Applied portable harness to {target}")


def main():
	parser = argparse.ArgumentParser(description=__doc__)
	parser.add_argument("--target", required=True, type=Path)
	parser.add_argument("--app-name", required=True)
	parser.add_argument("--app-title", required=True)
	parser.add_argument("--bench-name", required=True)
	parser.add_argument("--site-name", required=True)
	parser.add_argument("--manager", choices=["fm", "bench"], default="fm")
	args = parser.parse_args()
	config = {key: value for key, value in vars(args).items() if key != "target"}
	apply(args.target, config)


if __name__ == "__main__":
	main()
