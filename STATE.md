# Orvexa state

Active campaign O00 (foundation), started 2026-12-11 with principal authorization to bootstrap and borrow from Chatarium/Syntrava. See docs/ROADMAP.md for bounded scope. Existing MIT license preserved.

## This revision

- Authored charter, roadmap, architecture, source-based inheritance inventory and dependency/QA contract.
- Authored candidate uv/uv2nix flake and headless synthetic journal pilot with tests. No external services or UI.
- Actual locks, Nix realization, cache evidence and CI verification are pending; this is NOT a completed bootstrap. Nix unavailable in authoring runtime. Do not infer test success from source creation.
- Predecessor source refs pinned in inheritance inventory. No copied application code or private data.
- Initial choice: Python 3.12, Hatchling packaging, Pydantic and pytest; GTK4 and other libraries added only with first relevant slice.

## Next unfinished action

Inspect CI or generate authentic candidate locks in a Nix-capable environment; commit both locks, rerun strict CI, repair targeted packaging failures, demonstrate independent derivation/cache acceptance. Do not advance O01 while O00 incomplete. No human QA required yet unless an actual access boundary is encountered.

## O00 first CI diagnosis

- [Run 48770486442](https://github.com/sguzman/orvexa/actions/runs/48770486442) generated both real lockfiles and uploaded artifact 16516905418. Archive was downloaded and inspected: uv.lock 14623 bytes, flake.lock 2419 bytes. Not yet tracked.
- Failure was before tests: editable Hatchling build raised ModuleNotFoundError: No module named 'editables'. Add editables to build-system resolution and isolate lock consistency in bootstrap shell. Emit generated public lock text in CI logs to enable exact connector-side persistence; do not log credentials or private data. Next: recover exact generated locks and commit, then inspect corrected CI. No tests or cache gates passed yet.

## O00 corrected CI evidence

[Run 48770947205](https://github.com/sguzman/orvexa/actions/runs/48770947205), cdcdec3: editable build now succeeds; uv lock --check, 3/3 journal tests, packaged nix run (authored and local mock response), separate Pydantic and pytest derivations, warm and offline test runs (3/3 each), and source-only derivation identity probe passed. Pydantic drv /nix/store/aalx8cm7pf8vqkvxddvpvmi1dnkhrxwb-pydantic-2.14.4.drv; pytest drv /nix/store/8n8cvvgylgk0qjm43fpq84va6zia07iy-pytest-9.2.0.drv. Only deliberate tracked-lock acceptance gate failed. Both real locks recovered from timestamp-stripped CI log delimiters, structurally checked and committed in this revision. Strict CI with committed locks remains pending. Additional gate: demonstrate source edit visible in existing shell and independent dependency change in disposable copy; cross-machine remote substitution is a separate unverified property. No GTK or live services yet.

Expanded cache probe: in one already-entered offline Nix shell, mutate a disposable source marker and import again without rebuilding, restore source under trap; in isolated copy add pinned six via uv without sync, verify existing Pydantic/pytest derivation IDs and run the new package in the built runtime. Strict CI for this added probe is pending. This tests an independent addition, not every possible update or remote cache availability.
