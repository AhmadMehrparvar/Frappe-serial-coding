# Eiva Persian Frappe

Eiva Persian Frappe contains Hamers Item Coding and Eiva CFO Reporting for ERPNext.
Its Bench app ID and Python package remain `hamers_item_coding`. This repository
also contains the shared development Harness. The current release candidate is
**1.2.0**. Catalog reconciliation against the live approved Sheet is still a
prerequisite to release the item coding changes.

The app package accepts Frappe `>=16.60.2,<17` and ERPNext `>=16.60.0,<17`
with Python 3.14. The latest stable Frappe 16.65.0 / ERPNext 16.62.0 pair
passed migration, asset build and all 56 app integration tests; fresh app
installation was separately tested on Frappe 16.64.0 / ERPNext 16.62.0. Read
[release and installation guidance](docs/release.md) before installing or
upgrading.

- [Development and verification](docs/hamers-development.md)
- [Persian operator guide](docs/operator-guide.fa.md)
- [Persian CFO reporting guide](docs/eiva-cfo-guide.fa.md)
- [Implementation plan](docs/implementation-plan.md)
- [Reusable harness tools](docs/reusable-harness.md)
- [Pinned skills and license notes](docs/skills.md)
- [Installation, upgrade and release](docs/release.md)

Run host checks from this repository:

```bash
python3 -m venv .venv
.venv/bin/pip install -r requirements-dev.txt
export PATH="$PWD/.venv/bin:$PATH"
./init.sh
python3 -B -m unittest discover -s tests -v
```

For app tests, link this checkout into a compatible v16 Bench and follow the disposable-site steps in the development guide.
