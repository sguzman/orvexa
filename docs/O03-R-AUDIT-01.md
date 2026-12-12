# O03-R — Backend evaluation, source audit 01

Status: source evidence only, no runtime acceptance. Frozen legacy mock implementation remains available.

## Pinned candidates

- omnigent-ai/omnigent v0.25.0: [19841e21189790ff0b3608f6c4d9d3366e3be7ee](https://github.com/omnigent-ai/omnigent/commit/19841e21189790ff0b3608f6c4d9d3366e3be7ee)
- can1357/oh-my-pi v19.5.1: [1260b67459232c47a4bfacc979d95c929f6e3525](https://github.com/can1357/oh-my-pi/commit/1260b67459232c47a4bfacc979d95c929f6e3525)
- OpenHands/software-agent-sdk v1.68.0: [ba2d18e0116df7274451156571d9e0f638a13594](https://github.com/OpenHands/software-agent-sdk/commit/ba2d18e0116df7274451156571d9e0f638a13594)

## Omnigent first

Reviewed pinned release files:
- [Python package manifest](https://github.com/omnigent-ai/omnigent/blob/19841e21189790ff0b3608f6c4d9d3366e3be7ee/pyproject.toml): Python >=3.12, setuptools, separate matching-version omnigent-client and omnigent-ui-sdk dependencies; PyYAML, MCP, FastAPI, SQLite/SQLAlchemy-related dependencies. google-re2 wheel is a documented native dependency concern. Repository contains uv.lock, no root flake found in tree. Do not merge its dependency graph into Orvexa's environment yet.
- [Agent YAML specification](https://github.com/omnigent-ai/omnigent/blob/19841e21189790ff0b3608f6c4d9d3366e3be7ee/docs/AGENT_YAML_SPEC.md): executable agent definitions, executor selection, custom ACP, local OS environment, MCP, subagent tools and policy sections.
- [Polly](https://github.com/omnigent-ai/omnigent/blob/19841e21189790ff0b3608f6c4d9d3366e3be7ee/examples/polly/config.yaml): configured director with declared subagents, model routing, delegated execution, inbox results and optional dynamic spawn.
- [OpenCode worker](https://github.com/omnigent-ai/omnigent/blob/19841e21189790ff0b3608f6c4d9d3366e3be7ee/examples/polly/agents/opencode/config.yaml): native OpenCode worker configuration.
- [Debby](https://github.com/omnigent-ai/omnigent/blob/19841e21189790ff0b3608f6c4d9d3366e3be7ee/examples/debby/config.yaml): two-model fan-out and critique. These are upstream examples, not our verified behavior. **Do not execute examples unchanged:** both include caller-process OS access without sandbox; Polly enables dynamic spawn and worker PR creation. Prompt instructions are not enforced topology or security boundaries.

Source tree includes mock LLM helpers, fake OpenCode E2E, spec parser/validator/roundtrip tests. Prefer these as no-credential feasibility probes, not real provider execution.

## Other candidates

Oh My Pi publishes headless RPC/ACP and a Python RPC client according to current upstream docs: https://github.com/can1357/oh-my-pi/blob/main/docs/rpc.md . It remains an alternate backend candidate or a worker harness. OpenHands SDK exposes ACP agent integration, but inspect pinned implementation and multi-agent policy support before scoring. Neither has been runtime-tested or deeply audited at pinned version yet.

## Replacement boundary

Orvexa owns user-authored configuration, effective run snapshot, project and campaign state, authored text, observed event journal and UI. Backend owns actual execution and native topology. Introduce a minimal capability-negotiated bridge only after seeing upstream interface. Canonical identity is local; upstream session IDs are backend/version scoped and opaque. Do not assume live sessions can be resumed by a different backend. A replacement must import portable definitions and history, and pass same conformance suite; migration of in-flight work is explicitly excluded. Backend-native extension config remains namespaced. Use upstream YAML directly or thin references where feasible; translate only portable features necessary for UI and future replacement. No extra scheduler just to simulate a missing backend.

## Next bounded gate

1. Resolve released package artifacts and packaging strategy from actual metadata, use an isolated Nix/uv2nix package graph (avoid changing Orvexa lock unnecessarily); no npm in Orvexa workflow. Assess whether packaged headless CLI requires bundled UI assets.
2. Verify CLI/version/config parsing in a private disposable HOME without provider credentials or actual calls. Investigate upstream fixture test entrypoints before running them; no untrusted provider login, real repository write, telemetry or live inference.
3. Compare two-agent synthetic topology, durable event access, restart/cancel/permission and local model routing contracts. Use upstream mock gateway only under isolated conditions. Distinguish schema validation from behavioral proof; do not select a default until capability evidence.
4. If blocked by unavailable Nix or packaging, record exact blocker and use CI. Keep alternate candidates as bounded fallbacks, not simultaneous integrations.
