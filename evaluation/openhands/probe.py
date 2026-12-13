"""Native SDK import only; no ACP bridge, provider or execution."""
import os
import socket
import sys
from importlib.metadata import version
from pathlib import Path

assert os.readlink("/proc/self/ns/net") != sys.argv[1]
assert {name for _, name in socket.if_nameindex()} == {"lo"}
assert Path(os.environ["HOME"]).stat().st_mode & 0o077 == 0
assert not any(k.endswith(("_API_KEY", "_TOKEN")) for k in os.environ)
assert version("openhands-sdk") == "1.68.0"
from openhands.sdk import Agent, Conversation, LLM, LocalConversation
from openhands.sdk import discover_agents, agent_definition_to_factory
assert all(callable(x) for x in (Agent, Conversation, LLM, LocalConversation,
                                discover_agents, agent_definition_to_factory))
print("OPENHANDS_IMPORT_PASS: pinned native SDK, conversation and subagent interfaces")
