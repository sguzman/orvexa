# O03 Harness adapter

Selected candidate: official Python ACP SDK 1.1.0 (stable 2026-11-26, Python >=3.10,<3.16). Use ACP v1 stdio, not experimental v2. Sources: https://pypi.org/project/agent-client-protocol/1.1.0/ ; https://agentclientprotocol.github.io/python-sdk/quickstart/ ; https://agentclientprotocol.github.io/python-sdk/api-reference/ . PyPI release files have no provenance attestations; lock hashes and CI verify exact dependency artifacts, not publisher identity. Keep uv/uv2nix independent derivations. No HTTP extra or provider dependency initially.

Predecessor contract audit: Chatarium docs/RELIABILITY.md R1–R9 and Syntrava docs/INTEGRATIONS.md S3. Retain authored-before-dispatch, durable observations, explicit uncertainty, local/remote identity distinction and responsive UI. Do not inherit browser transport or credentials.

## Slices
1. SDK probe: real local echo subprocess, negotiate protocol, create isolated session, stream exact Unicode chunks and verify stop reason. Generate genuine uv.lock with CI and verify strict lock, Nix package and existing regression gates before accepting. No provider connection.
2. Durable turn lifecycle: append versioned intent/dispatch/observed chunks/terminal outcome with correlation to immutable authored message and local session. Preserve v1 event replay; record uncertainty on crash after dispatch boundary. No auto-resend; no inference of remote acceptance from local writes.
3. Async adapter: bounded stdio, scoped remote session IDs, update validation, deny permission and file/terminal callbacks, timeouts, cancellation, cleanup and redacted diagnostics. One prompt per session at a time. No arbitrary external executable or automatic provider spend.
4. Native mock workflow: explicit local mock prompt, visible partial output, cancellation and unknown outcomes, independent storage worker, exact restart replay. No real provider by default.
5. Fault matrix: before/after dispatch, truncated stream, wrong session, crash, timeout, duplicate/stale updates, cancellation race, process exit and restart; ensure partial text survives and no silent retries.
6. Integrated synthetic acceptance and separate live eligibility gate. A real harness smoke is only permitted after operator configures an authorized executable/account and approves that smoke. If unavailable, record live unverified, continue offline scope without bypass.

First probe intentionally uses SDK sample-shaped client/agent APIs; runtime compatibility must be proven by CI before expanding. Fixture echo is not a model, real tool or sandbox. No file/terminal capabilities granted. 
