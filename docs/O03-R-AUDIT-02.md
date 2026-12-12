# O03-R — Alternative backend source audit 02

Pinned revisions are unchanged from [audit 01](O03-R-AUDIT-01.md). Source inspection is not independent runtime acceptance.

## Oh My Pi v19.5.1

- [Upstream flake](https://github.com/can1357/oh-my-pi/blob/1260b67459232c47a4bfacc979d95c929f6e3525/flake.nix) exports default and omp packages and apps; [package derivation](https://github.com/can1357/oh-my-pi/blob/1260b67459232c47a4bfacc979d95c929f6e3525/nix/package.nix) uses bun2nix, Bun compilation and Rust native addons, including upstream smoke-test. Consume the upstream flake directly at its commit in isolated evaluation; no npm or Orvexa lock changes required for a standalone probe. Build cost and substitution remain unverified.
- [Pinned RPC contract](https://github.com/can1357/oh-my-pi/blob/1260b67459232c47a4bfacc979d95c929f6e3525/docs/rpc.md) provides JSONL stdio, version negotiation, correlated prompt admission/results, abort, session switching/resume, event streaming and subagent subscriptions. Terminal events can omit already streamed messages; local durable observation is still necessary. Resume fails closed if the saved model cannot resolve. Host must drain stdout, including at shutdown.
- [Spawn policy](https://github.com/can1357/oh-my-pi/blob/1260b67459232c47a4bfacc979d95c929f6e3525/packages/coding-agent/src/task/spawn-policy.ts) implements allowed agent names, max recursion depth and disabled spawning; unspecified spawn policy is unrestricted. This is not evidence of an equivalent per-turn numerical cap.
- [RPC subagent registry](https://github.com/can1357/oh-my-pi/blob/1260b67459232c47a4bfacc979d95c929f6e3525/packages/coding-agent/src/modes/rpc/rpc-subagents.ts) exposes lifecycle/progress and persisted transcript reading. ACP implementation is present; mixed-harness orchestration remains unverified.

## OpenHands SDK v1.68.0

- [Subagent feature map](https://github.com/OpenHands/software-agent-sdk/blob/ba2d18e0116df7274451156571d9e0f638a13594/.agents/skills/verify-sdk/references/feature-map/S11-subagents-delegation.md) and [schema](https://github.com/OpenHands/software-agent-sdk/blob/ba2d18e0116df7274451156571d9e0f638a13594/openhands-sdk/openhands/sdk/subagent/schema.py) describe file-based Markdown/YAML frontmatter profiles, model routing, tools, budgets, iteration limits and confirmation mode. Upstream describes task delegation with final response, persistence/resume and metrics rollup; not yet independently run.
- [ACP feature map](https://github.com/OpenHands/software-agent-sdk/blob/ba2d18e0116df7274451156571d9e0f638a13594/.agents/skills/verify-sdk/references/feature-map/S21-acp-agent.md) describes external subprocess as a Conversation agent, load_session, event translation and cancellation. Built-in launch recipes often use npx; custom explicit commands are supported.
- **Conditional eligibility blocker:** [ACP implementation](https://github.com/OpenHands/software-agent-sdk/blob/ba2d18e0116df7274451156571d9e0f638a13594/openhands-sdk/openhands/sdk/agent/acp_agent.py) request_permission explicitly auto-approves by selecting the first option (or allow_once). Native SDK confirmation does not apply to ACP agent tools. Do not use that bridge for live execution unless a verified fail-closed boundary replaces this behavior. This does not establish that native non-ACP OpenHands agents have the same issue. Mixed native/ACP delegation remains unverified.
- Separate Python evaluation environment is plausible; SDK package resolution, license review and Nix build still needed. Do not run examples with real provider keys.

## Evidence comparison

| Capability | Omnigent | Oh My Pi | OpenHands |
|---|---|---|---|
| Nix package | CI verified | upstream flake source | pending resolution |
| Headless persistence/recovery | CI verified | RPC source | SDK source |
| Delegation/result delivery | CI verified | task/RPC source | task SDK source |
| Cancellation/recovery | CI verified | RPC source | ACP feature map |
| Dispatch policy | one-per-turn CI verified | names/depth source | native limits source |
| Mixed harness execution | parser only | unverified | ACP source; delegation unverified |
| General permission ceiling | unverified | unverified | ACP auto-approval conflict |

No default selected. Omnigent leads in independent verification, not necessarily total upstream functionality. Next bounded step: standalone pinned Oh My Pi Nix build and credential-free CLI/RPC readiness, shutdown and session probe in a loopback-only namespace with disposable HOME; inspect exact CLI flags and no-provider startup before executing. No live inference or dependencies in Orvexa's environment. Then compare synthetic execution and OpenHands isolated package/behavior. Keep O03-R at 4/7 until remaining gates actually pass.
