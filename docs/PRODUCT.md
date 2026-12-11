# Product charter

Orvexa is a Python prototyping workstation for AI-assisted projects, with a native GTK4 UI and provider-neutral orchestration core. The experiment succeeds when a real supervised multi-agent project can be carried through with durable context, explicit authority, and much less bespoke implementation than Chatarium. The Rust application is an eventual possible destination, not a required rewrite.

## Workstation surfaces

Project/session rail; searchable overview with status and attention; large selectable transcript and persistent composer; model/capability selection; attachments and context preview; collapsible inspection drawer; dedicated tool, memory, and coordination views. System light/dark themes and keyboard/IME support. Prefer native widgets and restrained technical design. Visual identity remains provisional until real screenshot review.

## Functional intent

- Projects, reusable instructions, logical conversations and replaceable session leaves; durable drafts and history; search, archive, export and explicit import preview.
- Agent harnesses (Codex, Gemini CLI, OpenCode, Goose, local models as candidates) via documented ACP when supported or narrowly scoped adapters otherwise. Capability matrix, not guessed feature parity. Prefer existing agent harnesses over rebuilding them.
- First-class MCP clients, discovery, bounded proposals and approvals, tool outputs with provenance, context admission and sandboxed execution.
- Director/worker graph with explicit directed permissions, immutable directives/results, status, correction, continuation, stop and handoff. Multi-agent critique (e.g. Gemini reviewing a primary agent) is a first-class use case, not uncontrolled conversation looping.
- Durable campaign/task definitions, acceptance gates, evidence, checkpoints, context pressure and successor preparation, supervised budgets and notifications. A continuation means the next unfinished authorized step, never a new goal. Status/reasoning markers may be parsed as untrusted hints, not execution authority.
- Local memory/context and optional scoped OpenViking integration; read-only uncertainty reconciliation, reviewed admission and revocation.
- Explicit provider usage/cost limits; no paid credits or automatic external actions without consent. Offline mock development is the default.

## Non-goals for the prototype

No hosted web-history parity, private web protocol reversal, credential scraping, personal browser automation, distributed compute platform, comprehensive agent framework reimplementation, mandatory Rust port, or performance-first optimization. Preserve the old projects as references.
