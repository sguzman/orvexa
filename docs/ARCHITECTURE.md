# Architecture

Start with one Python package under src/orvexa; use simple modules and composition before splitting distributions. Headless core owns behavior; native UI is a view/controller. Python is an implementation choice, not a wire format.

| Boundary | Contract |
|---|---|
| Domain | Pydantic strict, versioned immutable event models, UUIDs, explicit states; reject invalid/foreign IDs. |
| Persistence | SQLite transaction-backed append-only journal; one authoritative event history, rebuildable read projections; XDG-private data; writer off GTK main loop. |
| Harness | Typed capability discovery, frozen request snapshot, correlated streamed observations; ACP SDK or explicit CLI adapter when documented; mock default. |
| Tools | Official MCP SDK, typed proposal/approval/intent/outcome, deny by default, scoped sandbox/timeout/output limit and explicit context admission. |
| Coordination | Project membership + directed permission edge; immutable message ID; local delivery is not a remote send; revocation checked at dispatch. |
| Campaigns | Durable goal/tasks/evidence/status/approval; bounded next-step calculation, dry-run plans and idempotent resume; no interpretation of agent text as authorization. |
| UI | GTK4/PyGObject; native event loop, background worker for IO; simple reader/composer, separate overview and inspectable controls. |

Event sequence is durable before projection. Authoring must precede remote dispatch; append incremental deltas; distinguish delivery unknown from confirmed failure, cancel requested from confirmed cancelled. Reopen never triggers external actions. All sessions isolated unless an explicit user-approved route or context artifact admits data.

Library plan (candidates, not claims of installation): Pydantic, pytest, Hypothesis, PyGObject, official ACP/MCP SDKs, HTTPX, SQLite stdlib/FTS5, markdown-it-py, Pyright. Add narrowly when needed and test package-specific Nix overrides. Use stdlib when adequate. Avoid new service infrastructure until a real vertical slice needs it.

Cross-language contracts: versioned JSON/JSONL and SQLite migrations, exact text fixtures, event identity and ownership tests. Preserve source IDs and unknown states for opt-in read-only imports. No real private logs in tests.
