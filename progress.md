# Progress

## Current State - Last Updated 2026-12-02

Foundation features `feat-001` through `feat-005` remain verified. Studio support `feat-006` is verified. Feature `feat-007` adds mandatory local Conventional Commits and checks that generated projects start with independent state.

## Verification Evidence

- `./scripts/setup-skills.sh --restore`: PASS, 8 pinned local skills.
- Independent fetch of the official Frappe revision: PASS, whole-tree SHA256 matched.
- `./scripts/verify.sh fast`: PASS, 100/100.
- `python3 -B -m unittest discover -s tests -v`: PASS, 8/8. Overlay test checks Studio skill, guide, and routing policy.
- `./init.sh`: PASS before changes, fast harness validation 100/100.
- History review: the initial harness (`3d57b79`) and Studio support (`91125bd`) are the relevant prior implementations. No prior generated-state or commit-workflow implementation was found.
- `./scripts/verify.sh fast`: PASS after changes, 100/100.
- `python3 -B -m unittest discover -s tests -v`: PASS after changes, 10/10.
- `./init.sh`: PASS after changes; repeated invocation left files unchanged and fast validation at 100/100.
- `git diff --check`: PASS.

## Limits

The harness foundation was tested on Frappe 16.56.0. Studio runtime was not tested. Check the installed Framework release before Studio work. The skill and Studio guide target Frappe 16.60.2.

## Current Change

Feature `feat-007` is verified. The generated `AGENTS.md` previously required task authorization before commits. Root and generated instructions now require local Conventional Commits. The app overlay already uses independent starter templates; new tests verify they do not inherit harness feature history. No tracked obsolete artifacts or additional ignore rules were needed.

## 2026-12-05 integration

Feature `feat-008` is verified locally. The adopted app source is `832ba87787bd21b6d24348418eb5f529a919249f`.
Fast validation, 13 host tests, read-only integration, and 28 app tests on a marked disposable site passed.
See [Hamers development](docs/hamers-development.md) for runtime evidence and limits.
