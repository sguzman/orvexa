# Campaign roadmap

O00–O02 automated gates accepted; O03 active. Later campaigns are planned in dependency order; a new capability is not complete without evidence. A runnable synthetic vertical slice is favored over building abstractions ahead of use. Record exact commit/run evidence in STATE.md.

| ID | Campaign | Exit gate |
|---|---|---|
| O00 | Reproducible foundation (accepted) | Real uv.lock + flake.lock committed; Nix dev and runtime envs from uv2nix; independent dependency derivations and edit/warm/offline checks; headless synthetic pilot and green CI. |
| O01 | Native workspace (accepted; host QA deferred) | GTK4/PyGObject window with projects, session rail, reader, composer; durable scoped draft/selection, resize, light/dark, Unicode and actual X11/Wayland smoke; screenshots. |
| O02 | Durable conversations (accepted) | SQLite append-only typed events, projections, restart/crash injection, exact user text, isolated sessions, search/export, import preview from predecessors. |
| O03 | Harness adapter (active) | ACP SDK capability probe and deterministic mock subprocess transport; one authorized real harness smoke only when configured. Stream/cancel/errors and ambiguous dispatch, no blind retries. |
| O04 | Workstation workflow | Project instructions, immutable send context, attachments, capability-aware controls, overview, attention state, local checkpoint and successor lineage; end-to-end manual interaction. |
| O05 | MCP & execution trust | Official SDK discovery, validated args, scoped approval, bounded results, revocation, audit and sandbox tests. No default host shell. |
| O06 | Memory & continuity | Local context artifacts and optional OpenViking outbox/readback/recall; explicit admission, scope and revocation; disposable service smoke before live-complete claim. |
| O07 | Supervised multi-agent routing | Director + two workers, durable directed edges, critique/results, queue/approve/revoke, restart and denial tests; synthetic journey without automatic send. |
| O08 | Campaign execution | Versioned tasks/acceptance evidence, continuation/stop/input/QA/blocked states, explicit budgets, dry-run policy, audit, deduplication, safe interruption/resume; bounded authorized automation only. |
| O09 | Integrated dogfood | Multi-project session, mock and separately approved live adapters, tools, memory, critique, campaign continuation and rollover; package, offline recovery, accessibility and batched actual host QA. |
| O10 | Evaluate prototype | Document library reuse, code density, iteration latency, reliability gaps and actual user workflows; decide whether to retain Python, selectively move hot paths to Rust, or port a proven specification. |

## O00 execution order

1. Charter, predecessor audit, repo policies, durable state, initial implementation and candidate Nix/CI configuration.
2. Generate authentic lockfiles in a Nix-capable environment (bootstrap shell if missing); persist them to main; resolve build-system and platform failures with targeted overrides.
3. Verify the headless pilot, separate third-party derivations, warm/offline rerun and source-only change invariance. Record cold/warm evidence and explicitly distinguish remote cache availability. No next campaign until gate passed.
4. Native GTK dependency spike in O01; do not add PyGObject, MCP, ACP or other dependencies until their use is demonstrated.

O01–O10 may be subdivided into bounded slices within scope. Actual live accounts, inference spend, privileged execution and host deployment require explicit consent. No open-ended autonomous work on consumer websites.
