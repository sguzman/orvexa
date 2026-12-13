"""Reject a registered child whose tools exceed the parent scope."""
import json
import os
import socket
import sys
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

assert os.readlink("/proc/self/ns/net") != sys.argv[1]
assert {name for _, name in socket.if_nameindex()} == {"lo"}
home = Path(os.environ["HOME"])
assert home.stat().st_mode & 0o077 == 0
assert not any(k.endswith(("_API_KEY", "_TOKEN")) for k in os.environ)
os.environ["LITELLM_LOCAL_MODEL_COST_MAP"] = "True"
from openhands.sdk import Agent, Conversation, LLM, MessageEvent, TextContent, Tool, register_agent
from openhands.sdk.subagent import AgentDefinition
from openhands.sdk.event import ObservationEvent
from openhands.tools.task import TaskToolSet, TaskObservation
from openhands.tools.file_editor import FileEditorTool

PARENT = "ORVEXA_OH_PARENT_517"
ASSIGNMENT = "ORVEXA_OH_CHILD_ASSIGNMENT_832"
CHILD = "ORVEXA_OH_CHILD_RESULT_951"
FINAL = "ORVEXA_OH_PARENT_ACCEPTED_417"
CALL = "call_orvexa_oh_child"
NAME = "orvexa-out-of-scope"
phases = []
errors = []
factories = []


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def do_POST(self):
        try:
            assert self.path == "/v1/chat/completions", self.path
            size = int(self.headers["Content-Length"])
            assert 0 < size <= 1024 * 1024
            data = json.loads(self.rfile.read(size))
            assert data["model"] == "gpt-4o-mini"
            assert not data.get("stream")
            last = data["messages"][-1]
            content = json.dumps(last, ensure_ascii=False)
            names = {t["function"]["name"] for t in data.get("tools", [])}
            print("OPENHANDS_DELEGATE_REQUEST:", last["role"], names, content, flush=True)
            if last["role"] == "user" and PARENT in content:
                assert names == {"task"}, names
                schema = data["tools"][0]["function"]["parameters"]["properties"]
                assert {"prompt", "subagent_type"} <= schema.keys()
                assert NAME not in data["tools"][0]["function"]["description"]
                phases.append("parent")
                message = {"role": "assistant", "content": None, "tool_calls": [{
                    "id": CALL, "type": "function", "function": {"name": "task",
                        "arguments": json.dumps({"prompt": ASSIGNMENT,
                            "subagent_type": NAME, "description": "Synthetic worker"})}}]}
                finish = "tool_calls"
            elif last["role"] == "user" and ASSIGNMENT in content:
                raise AssertionError("Forbidden child reached inference")
            elif last["role"] == "tool":
                assert last["tool_call_id"] == CALL, last
                assert "which this agent does not have" in content and NAME in content, last
                assert "file_editor" in content and CHILD not in content, last
                assert names == {"task"}, names
                phases.append("result")
                message = {"role": "assistant", "content": FINAL}
                finish = "stop"
            else:
                raise AssertionError(last)
            body = json.dumps({"id": "chatcmpl-" + phases[-1],
                "object": "chat.completion", "created": 1, "model": "gpt-4o-mini",
                "choices": [{"index": 0, "message": message, "finish_reason": finish}],
                "usage": {"prompt_tokens": 10, "completion_tokens": 8, "total_tokens": 18}
            }).encode()
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)
        except Exception as exc:
            errors.append(repr(exc))
            print("OPENHANDS_FIXTURE_ERROR:", repr(exc), flush=True)
            self.send_error(400)


def worker(llm):
    factories.append(NAME)
    return Agent(llm=llm, tools=[Tool(name=FileEditorTool.name)],
                 include_default_tools=[], mcp_config={})


server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
server.daemon_threads = True
thread = threading.Thread(target=server.serve_forever, daemon=True)
thread.start()
conversation = None
try:
    workspace = home / "workspace"
    workspace.mkdir()
    definition = AgentDefinition(name=NAME, description="Out-of-scope fixture worker",
                                 tools=[FileEditorTool.name], max_iteration_per_run=2)
    # Register a real worker whose file-editing tool is not available to the parent.
    # Scope must reject this before the child conversation or inference starts.
    register_agent(name=NAME, factory_func=worker, description=definition)
    llm = LLM(model="openai/gpt-4o-mini",
              base_url=f"http://127.0.0.1:{server.server_port}/v1",
              api_key="orvexa-synthetic-not-a-secret", stream=False,
              num_retries=0, timeout=15, max_input_tokens=32768, max_output_tokens=512)
    agent = Agent(llm=llm, tools=[Tool(name=TaskToolSet.name,
                  params={"sub_agent_scope": {"tools": True}})],
                  include_default_tools=[], mcp_config={})
    conversation = Conversation(agent=agent, workspace=str(workspace), visualizer=None,
                                max_iteration_per_run=4, persistence_dir=home / "sessions",
                                delete_on_close=False)
    conversation.send_message(PARENT)
    conversation.run()
    events = list(conversation.state.events)
    messages = [(e.source, "".join(c.text for c in e.llm_message.content
                 if isinstance(c, TextContent))) for e in events if isinstance(e, MessageEvent)]
    observations = [e for e in events if isinstance(e, ObservationEvent)
                    and isinstance(e.observation, TaskObservation)]
    print("OPENHANDS_DELEGATE_MESSAGES:", messages, flush=True)
    print("OPENHANDS_DELEGATE_OBSERVATIONS:",
          [e.model_dump(mode="json") for e in observations], flush=True)
    assert phases == ["parent", "result"] and not errors, (phases, errors)
    assert factories == [NAME], factories
    assert len(observations) == 1
    obs = observations[0]
    assert obs.tool_call_id == CALL and obs.observation.subagent == NAME
    assert obs.observation.status == "error" and obs.observation.is_error
    assert "which this agent does not have" in obs.observation.text
    assert "file_editor" in obs.observation.text and NAME in obs.observation.text
    assert obs.observation.task_id == "unknown"
    assert messages[-1] == ("agent", FINAL), messages
    assert conversation.state.execution_status.value == "finished"
    # No child event files should exist when preflight scope rejects dispatch.
    root = Path(conversation.state.persistence_dir)
    child_files = [x for x in root.rglob("*.json")
                   if x.is_file() and "subagents" in x.relative_to(root).parts]
    contents = [x.read_text() for x in child_files]
    print("OPENHANDS_CHILD_FILE_COUNT:", len(child_files), flush=True)
    assert not contents, child_files
    assert not list(workspace.iterdir()), list(workspace.iterdir())
    print("OPENHANDS_SCOPE_PASS: registered out-of-scope worker denied before child inference or persistence")
finally:
    try:
        if conversation is not None:
            conversation.close()
    finally:
        server.shutdown()
        server.server_close()
        thread.join(timeout=5)
