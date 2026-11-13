"""Verify vendored skills, or restore missing trees at their exact revisions."""

import argparse
import re
import shutil
import tempfile
from pathlib import Path

from common import ROOT, digest, load, run


def check(root=ROOT, restore=False):
	entries = load(root / "skills.lock.json")["skills"]
	with tempfile.TemporaryDirectory(prefix="frappe-skills-") as temporary:
		clones = {}
		for entry in entries:
			target = root / entry["location"]
			if not target.resolve().is_relative_to((root / ".agents/skills").resolve()):
				raise ValueError("Skill location escapes .agents/skills")
			if not target.exists() and restore:
				key = (entry["repository"], entry["revision"])
				if not re.fullmatch(r"[0-9a-f]{40}", key[1]):
					raise ValueError("Skills must be pinned to a full commit SHA")
				if key not in clones:
					clone = Path(temporary) / str(len(clones))
					run(["git", "init", "-q", str(clone)])
					run(["git", "-C", str(clone), "fetch", "-q", "--depth=1", key[0], key[1]])
					run(["git", "-C", str(clone), "checkout", "-q", "--detach", "FETCH_HEAD"])
					clones[key] = clone
				source = clones[key] / entry["source_path"]
				if digest(source) != entry["sha256"]:
					raise ValueError("Upstream skill content does not match lock")
				target.parent.mkdir(parents=True, exist_ok=True)
				shutil.copytree(source, target)
			if not (target / "SKILL.md").is_file() or digest(target) != entry["sha256"]:
				raise ValueError(f"Missing or modified skill: {entry['name']}. Refusing overwrite.")
	print(f"PASS: {len(entries)} pinned local skills")


if __name__ == "__main__":
	parser = argparse.ArgumentParser(description=__doc__)
	parser.add_argument(
		"--restore", action="store_true", help="Fetch missing skills. Existing trees stay intact."
	)
	check(restore=parser.parse_args().restore)
