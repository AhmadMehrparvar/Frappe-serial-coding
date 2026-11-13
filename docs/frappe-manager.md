# Frappe Manager workflow

FM runs benches in Docker. Run FM and Docker commands on the host.
Run Bench with the container's frappe user, Python and services.
The usual host workspace is `<FM_ROOT>/sites/<BENCH_NAME>/workspace/frappe-bench`.
The adapter confirms a running service=frappe container and its bind mount before using it.
It accepts independent bench and site names.

```bash
fm start example-bench.localhost
fm shell example-bench.localhost -c 'pwd && bench version && ls sites'
fm code example-bench.localhost
```

Use `fm info` interactively only. It displays credentials. Do not save it in Git or logs.
FM 0.19.0 can raise `KeyError: services` for fm shell. The adapter uses Docker for automation to preserve quoting and exit status.
It never retries a failed mutating command on another transport.
The fallback uses `docker exec -i --user frappe` and the discovered bench directory.
It sets `FRAPPE_DOCKER_BUILD=1` to disable Bench's network update check at process exit.
No framework, Bench or Manager source is changed.

After a working-site patch review, run backup and migration explicitly inside the selected bench:

```bash
bench --site example-site.localhost backup
bench --site example-site.localhost migrate
```

These are container commands. If fm shell works, pass them with its `-c` option.
Otherwise use the environment adapter from host Python, with explicit project configuration.
Do not change the default site or enable tests on the working site.

References:

- https://opensource.rtcamp.com/Frappe-Manager/latest/
- https://opensource.rtcamp.com/Frappe-Manager/v0.19/commands/shell/
- https://opensource.rtcamp.com/Frappe-Manager/v0.19/commands/info/
- https://opensource.rtcamp.com/Frappe-Manager/v0.19/commands/start/
- https://opensource.rtcamp.com/Frappe-Manager/v0.19/commands/code/
- https://opensource.rtcamp.com/Frappe-Manager/v0.19/reference/architecture/
