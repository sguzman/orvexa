# Downstream-first, configuration-first architecture

Status: approved direction; backend selection and configuration format implementation pending.

## Product boundary

Orvexa is a native Linux project and campaign workstation. Consume maintained upstream execution, orchestration, provider, MCP and memory infrastructure wherever verified suitable. Evaluate Omnigent first, then Oh My Pi and OpenHands against the same workflows; choose one default orchestration backend rather than integrating every competitor simultaneously. OpenCode is the initial preferred interactive harness, not a compulsory default. Other harnesses are selectable per agent profile subject to tested backend capabilities. Retain existing ACP mock, GTK and durable journal as reference/fixture and fallback; no wholesale rewrite or duplicate engine without documented gap.

## Configuration as source of truth

Versioned, human-readable YAML is the proposed authoring format, independent of upstream-specific config. Git-tracked templates, agent profiles, project policy, topology, instructions, campaign steps, budgets, tool allowlists, model aliases, routing, QA criteria, UI preferences and local overrides must be authorable outside the GUI. Do not require repetitive clicking to assemble or restore teams. GUI reads, validates, previews and optionally edits the same representation; it is not the exclusive authoring surface.

Proposed precedence: shipped defaults < reusable template < project overrides < local overrides < explicit per-run settings. Security policy is a ceiling, not a permissive override: higher layers cannot grant unapproved credentials, spend, execution, MCP capabilities or external access. Resolve and persist exact effective configuration plus template revision and backend version for each run; never silently mutate running topology. Fail closed on unknown schema versions, missing profiles, unsupported capabilities, invalid edges, conflicting IDs, recursive includes and unbounded delegation cycles. Validate path confinement and reject unsafe YAML constructs. Secrets remain in local credential store/environment via symbolic references, never committed or embedded in templates. Models/auth references in examples are placeholders and may not be supported by the chosen backend.

Templates are portable between users and machines within their declared capability requirements. A backend adapter translates supported topology and policy to upstream-native config or API; preserve upstream-native options through explicitly namespaced validated extension fields when necessary. Unsupported options produce actionable diagnostics, not silent approximations. Do not implement a custom scheduler merely to normalize all possible backends.

## Intended operator flow (not implemented)

1. An assistant or human creates/updates a topology and instruction files in a Git repository.
2. Operator pulls or imports the template locally; CLI validates and previews effective config, missing dependencies, required credentials, capability gaps and approvals. GUI displays the same preview.
3. Operator chooses project/template and explicitly approves applicable live execution. Local defaults and credentials are resolved without altering shared source.
4. CLI or GUI launches the identical validated plan through selected backend and records the exact snapshot and revision.
5. Export/import round trip preserves topology and supported settings. Updates are diffable and do not rewrite active runs.

Acceptance: a fresh workspace can consume a repository-authored director/worker/reviewer template without manual node or edge creation; CLI and GTK agree on resolved configuration; invalid topology and unapproved live actions are rejected; restart preserves run provenance; backend-specific unsupported features are reported. Demonstrate dry-run first. No real account or spend without explicit consent.

See [research-team template](../templates/research-team/topology.yaml) for a non-executable design fixture. Schema, CLI commands, backend mapping and runtime behavior are deliberately not claimed implemented. Prefer upstream configuration reuse or translation rather than inventing a second full orchestration language.

## Immediate execution order

Freeze new bespoke harness features. Record last mock CI result, preserve branch history. Audit pinned upstream versions, licenses, Nix reproducibility, headless interfaces, local inference, multi-harness sessions, topology configuration, MCP/policies, durable state, cancellation/restart and campaign controls. Prefer headless package/runtime without npm in Orvexa's development workflow; document upstream build requirements and tradeoffs. Run bounded synthetic scenarios; compare evidence against charter, choose a default only after verification. Then define minimal schema and bridge with real upstream-supported topology examples, keeping the existing local fixtures. No simultaneous integrations of competing orchestrators unless evaluation requires an isolated proof.

Future self-built engine is explicitly permitted as a drop-in backend, subject to the same capability and conformance gates. Portable configurations and durable observations belong to Orvexa; active upstream sessions are not assumed migratable. See [initial source audit](O03-R-AUDIT-01.md).
