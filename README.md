# Hamers Item Coding development harness

This repository contains the Hamers Item Coding app and its development harness.
Use Frappe and ERPNext **v16.61.0** with Python 3.14 and Node 24 for app work.

- [Development and verification](docs/hamers-development.md)
- [Persian operator guide](docs/operator-guide.fa.md)
- [Implementation plan](docs/implementation-plan.md)
- [Reusable harness tools](docs/reusable-harness.md)
- [Pinned skills and license notes](docs/skills.md)

Run host checks from this repository:

```bash
python3 -m venv .venv
.venv/bin/pip install -r requirements-dev.txt
export PATH="$PWD/.venv/bin:$PATH"
./init.sh
python3 -B -m unittest discover -s tests -v
```

For app tests, link this checkout into a v16.61.0 Bench and follow the disposable-site steps in the development guide.
