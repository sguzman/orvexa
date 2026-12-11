# Predecessor evidence and reuse inventory

Source audit 2026-12-11: [Chatarium ccc6ea0](https://github.com/sguzman/chatarium/tree/ccc6ea0b6e92a888f12e164e16dbbe2968f98e6f) and [Syntrava 43e607e](https://github.com/sguzman/syntrava/tree/43e607e0d8a3129ff3ea0c0d37387a9c4875adc5). Reviewed READMEs and Chatarium AGENTS/product/local-first docs; Syntrava STATE, roadmap, migration, UX and integration plans. Feature/contract audit, not exhaustive code audit. No code or private data imported in bootstrap; predecessor CI is not Orvexa evidence.

| Source | Retain / redesign | Campaign |
|---|---|---|
| [Chatarium reliability](https://github.com/sguzman/chatarium/blob/ccc6ea0b6e92a888f12e164e16dbbe2968f98e6f/docs/RELIABILITY.md) and local-first contract | Durable authored text, journal, replay, unknown delivery, scoped history; simplify in SQLite/Python | O02/O03 |
| [Product vision](https://github.com/sguzman/chatarium/blob/ccc6ea0b6e92a888f12e164e16dbbe2968f98e6f/docs/PRODUCT_VISION.md) | Logical container vs session leaf, rollover, director/worker, tool provenance; preserve language-neutral concepts | O04/O07 |
| [Coordination workspace](https://github.com/sguzman/chatarium/blob/ccc6ea0b6e92a888f12e164e16dbbe2968f98e6f/docs/COORDINATION_WORKSPACE.md) | Typed messages, scoped edges, queues, approvals; do not copy old automatic wake leases | O07/O08 |
| [Memory lifecycle](https://github.com/sguzman/chatarium/blob/ccc6ea0b6e92a888f12e164e16dbbe2968f98e6f/docs/OPENVIKING_MEMORY_LIFECYCLE.md) | Durable outbox, create-only artifact, verification/read-only reconciliation, scoped recall | O06 |
| [Syntrava UX](https://github.com/sguzman/syntrava/blob/43e607e0d8a3129ff3ea0c0d37387a9c4875adc5/docs/UX.md) | Native layout, collapsible rail, keyboard/Unicode, screenshots normal/narrow; inspect real GTK implementation before porting | O01 |
| [Syntrava state](https://github.com/sguzman/syntrava/blob/43e607e0d8a3129ff3ea0c0d37387a9c4875adc5/STATE.md) | Actual X11/Weston smoke, isolated XDG, background SQLite writer; previous host crash is not resolved evidence | O01/O02 |
| [Syntrava integrations](https://github.com/sguzman/syntrava/blob/43e607e0d8a3129ff3ea0c0d37387a9c4875adc5/docs/INTEGRATIONS.md) | Negative tests and explicit trust boundaries; modern SDKs instead of hand-rolled protocols | O03/O05/O06/O07 |

Inspect corresponding implementation and sanitized fixtures at the beginning of each campaign, record exact paths/commits, port tests first where sensible. Old remote/browser experiments remain parked. No changes to Chatarium or Syntrava. Preserve MIT notices on any copied material.
