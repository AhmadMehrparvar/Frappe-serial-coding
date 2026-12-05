"""Discover FM mounts or use an explicit native Bench directory."""

import json
import os
import shlex
from pathlib import Path

from common import run, validate_config


class Environment:
	def __init__(self, config):
		validate_config(config)
		self.config = config
		self.manager = config["manager"]
		self.transport = "bench"
		self.container = None
		if self.manager == "bench":
			bench_path = config.get("bench_path") or os.environ.get("FRAPPE_BENCH")
			if not bench_path:
				raise ValueError("Set bench_path in .harness/local.json or set FRAPPE_BENCH")
			self.host_bench = Path(bench_path).expanduser().resolve()
			self.bench = str(self.host_bench)
		elif self.manager == "fm":
			self._discover_fm()
		else:
			raise ValueError("manager must be fm or bench")
		if not (self.host_bench / "sites/apps.txt").is_file():
			raise ValueError("Discovered directory is not a Bench")
		self.execute(["test", "-f", "sites/" + config["site_name"] + "/site_config.json"])

	def _discover_fm(self):
		ids = run(
			["docker", "ps", "-q", "--filter", "label=com.docker.compose.service=frappe"],
			capture_output=True,
		).stdout.split()
		matches = []
		for container_id in ids:
			info = json.loads(run(["docker", "inspect", container_id], capture_output=True).stdout)[0]
			for mount in info["Mounts"]:
				source = Path(mount["Source"])
				if mount["Type"] != "bind" or source.parent.name != self.config["bench_name"]:
					continue
				candidate = source / "frappe-bench"
				if (candidate / "sites/apps.txt").is_file():
					matches.append(
						(info["Name"].lstrip("/"), candidate, mount["Destination"] + "/frappe-bench")
					)
		if len(matches) != 1:
			raise ValueError(f"Expected one running FM frappe workspace, found {len(matches)}. Run fm start.")
		self.container, self.host_bench, self.bench = matches[0]
		# FM 0.19 shell does not preserve complex quoting reliably. Use Docker's
		# argv boundary and exit status for automation in the discovered FM bench.
		self.transport = "docker"
		print("Using discovered FM Docker container as frappe.")

	def execute(self, args, *, input=None, capture=False, sites=False):
		cwd = self.bench + ("/sites" if sites else "")
		command = "cd " + shlex.quote(cwd) + " && " + shlex.join(args)
		command = "export FRAPPE_DOCKER_BUILD=1; " + command
		if self.transport == "docker":
			argv = ["docker", "exec", "-i", "--user", "frappe", self.container, "bash", "-lc", command]
		else:
			return run(
				args,
				cwd=cwd,
				input=input,
				capture_output=capture,
				env={**os.environ, "FRAPPE_DOCKER_BUILD": "1"},
			)
		return run(argv, input=input, capture_output=capture)

	def python(self, code, args=(), *, capture=False):
		return self.execute([self.bench + "/env/bin/python", "-c", code, *args], sites=True, capture=capture)

	def site(self, site, *args, **kwargs):
		return self.execute(["bench", "--site", site, *args], **kwargs)

	def describe(self):
		return {"transport": self.transport, "host_bench": str(self.host_bench), "bench": self.bench}
