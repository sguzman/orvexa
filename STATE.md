# Orvexa state

Active campaign O01 (native workspace). O00 accepted on 2026-12-11. Existing MIT license preserved. Read docs/ROADMAP.md and AGENTS.md.

## O00 accepted evidence

- [Strict CI 48774303297](https://github.com/sguzman/orvexa/actions/runs/48774303297) and [expanded CI 48774375183](https://github.com/sguzman/orvexa/actions/runs/48774375183) green at 487cbbd and 2a1dd76 respectively. Both authentic locks tracked, lock consistency, 3/3 journal tests, packaged executable, warm/offline execution, separate derivations and source-only identity check passed. Existing editable shell imports changed source immediately; adding six 1.17.0 in disposable copy preserves Pydantic and pytest derivations.
- Pydantic drv /nix/store/aalx8cm7pf8vqkvxddvpvmi1dnkhrxwb-pydantic-2.14.4.drv; pytest drv /nix/store/8n8cvvgylgk0qjm43fpq84va6zia07iy-pytest-9.2.0.drv. Distinct store outputs observed. Remote cross-machine substitution, arbitrary dependency updates and formal cold/warm benchmarks remain unverified; local cache gate accepted.
- Earlier editable Hatchling failure corrected by adding editables to build-system resolution. Original evidence retained in Git history.
- Predecessor audit and charter complete; no copied application code/private data. Python 3.12, Hatchling, Pydantic, pytest; no external dispatch.

## O01 next slice

Introduce PyGObject via uv/uv2nix, native GTK4 dependencies via Nix, and a small installed window with deterministic smoke. Generate new genuine uv.lock using CI, then verify strict build and graphical smoke before workspace features. No live services. Human QA deferred until useful batched native workspace review.

O01.1 candidate: PyGObject and pycairo source build overrides, GTK4 wrapper and native mapping smoke authored. CI regenerates stale uv lock and emits it for persistence; first X11 mapping check only. Wayland, editable GTK runtime, workspace UI, and lock persistence are pending. No claim of runtime success yet.

O01.1 first GTK CI [48777609290](https://github.com/sguzman/orvexa/actions/runs/48777609290): genuine updated uv lock generated, lock consistency passed; pycairo 1.29.2 build failed because meson-python could not find ninja >=1.8.2. No native window test ran. Persist CI-generated uv.lock, retain unchanged Nix lock if identical, add pkgs.ninja to both meson source-build overrides. Corrected CI pending. O00 historical acceptance remains valid; expanded dependency closure needs regression verification.

O01.1 [CI 48779693276](https://github.com/sguzman/orvexa/actions/runs/48779693276): Ninja correction advanced through Pycairo build and PyGObject C compilation; PyGObject Cairo bridge failed on missing py3cairo.h. Add the exact uv2nix Pycairo derivation as build input and its installed Python header directory to CFLAGS. No duplicate Nixpkgs Python binding. Strict lock check passed; runtime and graphical smoke remain unverified. Candidate header path needs CI verification.

O01.1 [CI 48780361889](https://github.com/sguzman/orvexa/actions/runs/48780361889): PyGObject compilation and 3/3 synthetic tests, packaged headless runtime passed. Installed desktop launched Python but gi.require_version Gtk 4.0 failed: Namespace Gtk not available. Explicit GI_TYPELIB_PATH from Nix GTK and introspection dependencies added to packaged wrapper and editable shell; added editable graphical smoke. Candidate fix pending CI. No graphical success yet; locks unchanged.

O01.1 [CI 48781926367](https://github.com/sguzman/orvexa/actions/runs/48781926367) green at 5133663: actual GTK window mapped in both installed and editable X11 environments; three journal tests passed, locks unchanged, offline/warm and dependency addition regressions passed. Wayland remains pending. Begin O01.2 fixture workspace; no actual persistence or providers yet. Next: verify selection and isolated drafts, normal/narrow screenshots and headless Wayland mapping before proceeding to O01.3.

O01.2 [CI 48792761114](https://github.com/sguzman/orvexa/actions/runs/48792761114) green at 7a1f6ff: installed normal/narrow and editable X11 workspace mapped; all three Unicode draft isolation and collapse checks passed. Headless journal and cache regressions green. Added disposable actual X11 screenshot capture with geometry/color guards and headless Weston/Wayland smoke using isolated XDG paths and explicit GDK backend. Both new checks are pending CI; screenshots must be inspected before visual acceptance. No durable workspace yet. Next: verify screenshot/Wayland evidence, then O01.3. No new Python dependencies or lock changes.

O01.2 accepted fixture gate: [CI 48796913373](https://github.com/sguzman/orvexa/actions/runs/48796913373) at 7b6bbba passed X11 and headless Weston mapping, draft isolation, cache regressions and screenshot capture. [Artifact 16527994356](https://github.com/sguzman/orvexa/actions/runs/48796913373/artifacts/16527994356) downloaded; both 1220x740 and 930x740 PNGs visually inspected 2026-12-11. No obvious clipping in fixture, readable labels and composer. Styling is rudimentary: rail heading lacks padding, selection has no clear highlight, text surfaces lack inset. Address during O01.4; host IME, dark theme, actual Hyprland remain unverified. Begin O01.3 with isolated SQLite catalog and tests, then wire GTK. No provider dispatch.

O01.3 [CI 48806480333](https://github.com/sguzman/orvexa/actions/runs/48806480333) green at bb3d4d2: 6/6 tests including catalog restart, ownership and schema validation; all graphical and cache regressions passed. Introduced a single FIFO background catalog worker, transactional snapshot and idempotent initial workspace seed with restart test. This is the storage-side integration foundation; GTK still uses fixture until the next slice. Worker tests pending. No new dependencies. Next: wire GTK to worker with asynchronous result handling, draft acknowledgement and persisted selection, then creation/rename controls and restart smoke.
