# Orvexa engineering contract

Read STATE.md and docs/ROADMAP.md first. Continue only the next unfinished slice of the authorized campaign. Keep durable evidence and exact commit/run references in STATE.md, not README. Report completed, pending, blocked and unverified separately. Do not add scope to keep a campaign alive.

- Python-first rapid experimentation, Linux/Wayland first, GTK4/PyGObject native interface. Prefer reusable maintained libraries; avoid bespoke protocol stacks and frameworks.
- uv owns pyproject.toml and uv.lock; uv2nix/pyproject.nix own separately realized Python derivations. Native dependencies come from Nix. No pip scripts, npm, or parallel dependency universe. Commit actual generated uv.lock and flake.lock; never fabricate locks. Normal editing runs directly from checkout with a cached editable shell, not uv run or package rebuilds.
- Cache acceptance precedes expanding dependencies. Verify per-package drvPaths and store outputs, source-only edits and offline/warm execution; distinguish local reuse from remote substitution. Prefer wheels when available; narrowly document sdist overrides.
- Use typed domain models, stable IDs, small modules, language-neutral versioned fixtures, strict validation at boundaries. No speculative abstraction; prefer vertical slices.
- User above director above delegated workers. Dry-run default, explicit approvals for live dispatch, no implicit spend or unrestricted shell. Authorized APIs/CLI/ACP/MCP only; no bypass of access controls or service limits. Do not revive paused browser/consumer-history transport work.
- Exact authored text durable before send; incremental observations durable; ambiguous delivery remains unknown; no blind resends. Conversations isolated, cross-context admission explicit and auditable. Store credentials outside Git; redact logs and fixtures.
- All routine test/QA automation belongs in repo; human involvement only for real consent/credentials or batched visual/host verification not possible otherwise. Do not request secrets or personal browser profile access.
- Never modify predecessor repositories or migrate private data without explicit permission. Preserve license notices when borrowing code. Current Orvexa license MIT.

- Downstream-first pivot approved: read docs/DOWNSTREAM-CONFIGURATION.md. Freeze bespoke execution work pending O03-R backend evaluation. One validated default orchestrator, selectable harnesses per profile. Configuration-first: versioned repo-authored YAML templates and CLI/GUI parity, no mandatory manual agent topology assembly. Keep secrets local; enforce capability/approval ceilings and immutable effective run configuration. Never claim design fixtures are executable.
