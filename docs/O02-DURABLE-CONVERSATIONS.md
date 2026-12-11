# O02 durable conversations

Existing O00 journal: immutable version-1 authored/mock-response records, stable UUID, SQLite sequence, exact text, idempotent append, scoped history. O01 catalog is separate and stores project/session membership, selection and drafts. It is not a transcript authority.

Execution slices:
1. Harden existing journal without breaking version-1 records: atomic local batches, exact duplicate semantics, indexed scoped history, identity validation. Test rollback and legacy compatibility.
2. Add explicit versioned conversation event vocabulary and deterministic projection, preserving v1 history. Bind journal reads/writes to catalog session ownership on a single background owner. Define failure behavior at the database boundary; no provider dispatch.
3. Wire local authoring and reader to durable history; prove exact text, ordering, isolation, restart and injected failure. No live send.
4. Scoped search and versioned export, tests for Unicode and isolation.
5. Read-only predecessor import previews using synthetic fixtures; no private data migration or predecessor writes.
6. Integrated acceptance and evidence.

Invariants: event IDs globally unique; identical replay is a no-op, conflicting identity aborts the entire batch. Sequence is assigned only by SQLite; history ordered by sequence. Payload identity and conversation match persisted indexes. No edit/delete of historical events via application APIs. No inferred provider completion. Local batch atomicity does not imply remote dispatch atomicity. Preserve exact authored text. Existing v1 data remains readable. Database corruption fails explicitly rather than silently merging records.

## Acceptance

All six slices accepted on 2026-12-11. Integrated evidence: [CI 48881504932](https://github.com/sguzman/orvexa/actions/runs/48881504932) at 9a4ef0c; individual evidence in STATE.md. Automated scope only. Native file chooser interaction and host-specific QA deferred O09; preview is deliberately not migration. No provider dispatch. No claim of hardware power-loss safety or large-scale search benchmarks.
