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
