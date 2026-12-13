"""Native task tool availability, not delegation execution."""
import os
import socket
import sys
from importlib.metadata import version
from pathlib import Path

assert os.readlink("/proc/self/ns/net") != sys.argv[1]
assert {name for _, name in socket.if_nameindex()} == {"lo"}
assert Path(os.environ["HOME"]).stat().st_mode & 0o077 == 0
assert not any(k.endswith(("_API_KEY", "_TOKEN")) for k in os.environ)
assert version("openhands-sdk") == version("openhands-tools") == "1.68.0"
from openhands.tools.task import TaskToolSet, TaskAction
schema = TaskAction.model_json_schema()
assert {"prompt", "subagent_type"} <= schema["properties"].keys()
print("OPENHANDS_TASK_IMPORT_PASS:", TaskToolSet.name, schema)
