"""Offline configuration parser probe, never start an agent."""
from importlib.metadata import version
from pathlib import Path
from omnigent.spec import load

assert version("omnigent") == "0.25.0"
assert version("omnigent-client") == "0.25.0"
assert version("omnigent-ui-sdk") == "0.25.0"
spec = load(Path(__file__).parent / "fixture")
assert spec.name == "orvexa-parser-probe"
assert spec.spec_version == 1
print("Omnigent pinned package imports and native YAML parser passed")

# Native directory bundle with two distinct harnesses. Parse only.
team = load(Path(__file__).parent / "team", expand_env=False,
            enforce_handler_allowlist=True)
assert team.name == "orvexa-team-probe"
assert {a.name: a.executor.harness_kind for a in team.sub_agents} == {
    "researcher": "opencode-native", "reviewer": "codex"}
print("Native mixed-harness team bundle validated")
