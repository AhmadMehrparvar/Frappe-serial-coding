# Development

Open the app repository, then read AGENTS.md and run:

```bash
python3 -m venv .venv
.venv/bin/pip install -r requirements-dev.txt
export PATH="$PWD/.venv/bin:$PATH"
./init.sh
./scripts/verify.sh integration
```

Static checks use host Python 3.12+, Node 20+, Bash, Git and Ruff.
Runtime checks use the bench's own Python. Do not install Frappe into the host environment.
The app supports Frappe 16. Other versions need a reviewed scaffold and test-runner adapter.

For FM, start or inspect the existing bench on the host:

```bash
fm start example-bench.localhost
fm code example-bench.localhost
fm shell example-bench.localhost -c 'bench --site example-site.localhost list-apps'
```

FM 0.19.0 may fail with `KeyError: services` in shell. The adapter discovers its Docker mount and runs as frappe. It uses Docker for reliable quoting and exit status.
Use `scripts/harness/environment.py` through the verification or bootstrap scripts for this fallback.
Do not paste `fm info` output into a report. It contains credentials.

For a native bench, set the ignored `.harness/local.json` to `{"bench_path":"/your/bench"}`.
Set `manager` to `bench` in project configuration when moving from FM to a native bench.
Do not change the bench's default site. Always pass the explicit site name.

To resume: read plan, progress, handoff and feature state, inspect Git status, then select one eligible feature.
Record the actual command and output summary after each meaningful check.
To finish: review the diff, update state and handoff, and report any checks that did not run.
