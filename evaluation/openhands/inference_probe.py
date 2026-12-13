"""Native SDK synthetic inference; no tools, real credentials or external network."""
import json
import os
import socket
import subprocess
import uuid
import sys
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

assert os.readlink("/proc/self/ns/net") != sys.argv[1]
assert {name for _, name in socket.if_nameindex()} == {"lo"}
home = Path(os.environ["HOME"])
assert home.stat().st_mode & 0o077 == 0
assert not any(k.endswith(("_API_KEY", "_TOKEN")) for k in os.environ)
# Configure before importing LiteLLM; the namespace is the enforcement boundary.
os.environ["LITELLM_LOCAL_MODEL_COST_MAP"] = "True"
from openhands.sdk import Agent, Conversation, LLM, MessageEvent, TextContent

def message_snapshot(conversation):
    return [e.model_dump(mode="json") for e in conversation.state.events
            if isinstance(e, MessageEvent)]


def restore():
    # Fresh interpreter; no fixture server or run() in the restoring process.
    manifest = json.loads((home / "recovery.json").read_text())
    llm = LLM(model="openai/gpt-4o-mini", base_url=manifest["base_url"],
              api_key="orvexa-synthetic-not-a-secret", stream=False,
              num_retries=0, timeout=15, max_input_tokens=32768, max_output_tokens=512)
    agent = Agent(llm=llm, tools=[], include_default_tools=[], mcp_config={})
    conversation = Conversation(agent=agent, workspace=str(home / "workspace"),
                                visualizer=None, max_iteration_per_run=3,
                                persistence_dir=home / "sessions",
                                conversation_id=uuid.UUID(manifest["id"]),
                                delete_on_close=False)
    try:
        assert str(conversation.state.id) == manifest["id"]
        observed = message_snapshot(conversation)
        print("OPENHANDS_RESTORED_MESSAGES:", json.dumps(observed, ensure_ascii=False), flush=True)
        assert observed == manifest["messages"], (observed, manifest["messages"])
        assert conversation.state.execution_status.value == "finished"
        print("OPENHANDS_RECOVERY_PASS: fresh process, exact persisted messages and conversation ID")
    finally:
        conversation.close()


if len(sys.argv) == 3:
    assert sys.argv[2] == "restore"
    restore()
    sys.exit(0)


PROMPT = "Orvexa native SDK fixture: café 漢字"
ANSWER = "Synthetic OpenHands answer: café 漢字"
requests = []
errors = []


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def do_POST(self):
        try:
            assert self.path == "/v1/chat/completions", self.path
            size = int(self.headers["Content-Length"])
            assert 0 < size <= 1024 * 1024
            data = json.loads(self.rfile.read(size))
            requests.append(data)
            assert data["model"] == "gpt-4o-mini", data["model"]
            assert not data.get("tools"), data.get("tools")
            assert not data.get("stream"), data.get("stream")
            assert PROMPT in json.dumps(data["messages"], ensure_ascii=False)
            body = json.dumps({
                "id": "chatcmpl-orvexa-native", "object": "chat.completion",
                "created": 1, "model": "gpt-4o-mini",
                "choices": [{"index": 0, "message": {"role": "assistant",
                             "content": ANSWER}, "finish_reason": "stop"}],
                "usage": {"prompt_tokens": 10, "completion_tokens": 8,
                          "total_tokens": 18}
            }, ensure_ascii=False).encode()
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)
        except Exception as exc:
            errors.append(repr(exc))
            print("OPENHANDS_FIXTURE_ERROR:", repr(exc), flush=True)
            self.send_error(400)


server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
server.daemon_threads = True
thread = threading.Thread(target=server.serve_forever, daemon=True)
thread.start()
conversation = None
try:
    workspace = home / "workspace"
    workspace.mkdir()
    llm = LLM(model="openai/gpt-4o-mini",
              base_url=f"http://127.0.0.1:{server.server_port}/v1",
              api_key="orvexa-synthetic-not-a-secret",
              stream=False, num_retries=0, timeout=15,
              max_input_tokens=32768, max_output_tokens=512)
    agent = Agent(llm=llm, tools=[], include_default_tools=[], mcp_config={})
    conversation = Conversation(agent=agent, workspace=str(workspace),
                                visualizer=None, max_iteration_per_run=3,
                                persistence_dir=home / "sessions", delete_on_close=False)
    conversation.send_message(PROMPT)
    conversation.run()
    messages = [e for e in conversation.state.events if isinstance(e, MessageEvent)]
    observed = [(e.source, "".join(c.text for c in e.llm_message.content
                                  if isinstance(c, TextContent))) for e in messages]
    print("OPENHANDS_MESSAGES:", observed, flush=True)
    print("OPENHANDS_STATUS:", conversation.state.execution_status, flush=True)
    assert ("user", PROMPT) in observed, observed
    assert ("agent", ANSWER) in observed, observed
    assert conversation.state.execution_status.value == "finished"
    assert len(requests) == 1 and not errors, (len(requests), errors)
    print("OPENHANDS_SYNTHETIC_PASS: native conversation, exact Unicode messages, one loopback request")
    manifest = {"id": str(conversation.state.id),
                "base_url": llm.base_url,
                "messages": message_snapshot(conversation)}
    (home / "recovery.json").write_text(json.dumps(manifest, ensure_ascii=False))
    conversation.close()
    conversation = None
    subprocess.run([sys.executable, __file__, sys.argv[1], "restore"],
                   check=True, timeout=60)
    assert len(requests) == 1 and not errors, (len(requests), errors)
    print("OPENHANDS_NO_REPLAY_PASS: recovery caused no additional provider request")

finally:
    try:
        if conversation is not None:
            conversation.close()
    finally:
        server.shutdown()
        server.server_close()
        thread.join(timeout=5)
