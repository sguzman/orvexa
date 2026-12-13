# O03-R — Oh My Pi native delegation probe contract

Pinned revision: `1260b67459232c47a4bfacc979d95c929f6e3525`.

## Evidence and scope

Cancellation, basic execution and completed-session restoration are accepted from CI run 49055899207. Native delegation is not yet tested.

Sources inspected at the pin:
- [Task wire schema](https://github.com/can1357/oh-my-pi/blob/1260b67459232c47a4bfacc979d95c929f6e3525/docs/tools/task.md)
- [Agent discovery](https://github.com/can1357/oh-my-pi/blob/1260b67459232c47a4bfacc979d95c929f6e3525/docs/task-agent-discovery.md)
- [Spawn policy](https://github.com/can1357/oh-my-pi/blob/1260b67459232c47a4bfacc979d95c929f6e3525/packages/coding-agent/src/task/spawn-policy.ts)
- [Settings](https://github.com/can1357/oh-my-pi/blob/1260b67459232c47a4bfacc979d95c929f6e3525/packages/coding-agent/src/task/settings.ts)
- [RPC](https://github.com/can1357/oh-my-pi/blob/1260b67459232c47a4bfacc979d95c929f6e3525/docs/rpc.md)

## Implementation contract (not executed)

Use existing pinned Nix binary, network namespace, fresh private HOME and standard-library mock. Preserve the original readiness and execution probes. Separate delegation fixture and session. Use parent --tools task rather than --no-tools; verify actual advertised tool schema before supplying synthetic call. Disable extensions and context discovery as far as compatible with explicit custom agent discovery. No external provider, MCP servers, shell or write tools. Author the child definition in the private user agent directory. Candidate frontmatter: name and description, explicit fixture model, blocking true, tools: [], mcp: none, spawns: [], memory: false, skills: []. Explicitly pin task.batch true, task.maxRecursionDepth 1, task.maxConcurrency 1, task.workerThreads 0, task.isolation.enabled false. Validate actual effective tool list rather than assuming config suffices.

Mock phases: parent native task tool call (batched context and one task with agent, name, task and solutionSpace); child receives unique assignment, produces unique sentinel; parent receives actual tool result containing sentinel, produces final response. Distinguish phases by message content/roles and advertised tools, not merely call order. Subscribe to events before prompt; verify lifecycle and get_subagents registry, get_subagent_messages registered child transcript. Exact inference count and correlated terminal success; fail on unexpected tool/host requests. Inspect actual schema/return structures before implementing assertions. Keep parent/child request and event diagnostics synthetic only.

Negative follow-up: test named-agent restrictions or depth denial with provider evidence that forbidden child never ran. Do not conflate concurrency limit with per-turn dispatch budget. No claim that upstream natively enforces Omnigent's one-per-turn policy. If missing, record gap rather than silently implement a replacement backend.

No production adapter or default backend selection in this tranche.
