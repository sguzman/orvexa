"""Native SDK async interrupt evaluation; synthetic loopback only."""
import asyncio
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
# Configure before importing LiteLLM; the namespace is the enforcement boundary.
os.environ["LITELLM_LOCAL_MODEL_COST_MAP"] = "True"
from openhands.sdk import Agent, Conversation, LLM, MessageEvent, TextContent

PROMPT = "Orvexa native SDK fixture: café 漢字"
CANCEL = "Orvexa held cancellation fixture"
release = threading.Event()
ANSWER = "Synthetic OpenHands answer: café 漢字"
requests = []
deltas = []
first_delta = threading.Event()


def on_token(chunk):
    for choice in chunk.choices:
        delta = getattr(choice, "delta", None)
        content = getattr(delta, "content", None)
        if content:
            deltas.append(content)
            first_delta.set()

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
            assert data.get("stream") is True, data.get("stream")
            # SDK may merge consecutive user messages into one provider message.
            # Distinguish the newest assignment by its last marker occurrence.
            last = json.dumps(data["messages"][-1], ensure_ascii=False)
            assert data["messages"][-1]["role"] == "user", last
            assert CANCEL in last or PROMPT in last, last
            cancelling = last.rfind(CANCEL) > last.rfind(PROMPT)
            print("OPENHANDS_CANCEL_REQUEST:", len(requests), last, flush=True)
            assert cancelling == (len(requests) == 1), last
            assert len(requests) <= 2, len(requests)
            self.send_response(200)
            self.send_header("Content-Type", "text/event-stream")
            self.send_header("Cache-Control", "no-cache")
            self.end_headers()

            def emit(delta, finish=None):
                body = {"id": "chatcmpl-orvexa-cancel" if cancelling else "chatcmpl-orvexa-followup", "object": "chat.completion.chunk",
                        "created": 1, "model": "gpt-4o-mini",
                        "choices": [{"index": 0, "delta": delta, "finish_reason": finish}]}
                self.wfile.write(("data: " + json.dumps(body, ensure_ascii=False) + "\n\n").encode())
                self.wfile.flush()

            emit({"role": "assistant"})
            emit({"content": "Synthetic "})
            if cancelling:
                assert release.wait(40), "cancellation fixture release timeout"
                return
            # Prove the SDK callback is delivered before the stream completes.
            assert first_delta.wait(10), "no live token callback"
            emit({"content": "OpenHands answer: "})
            emit({"content": "café 漢字"})
            emit({}, "stop")
            self.wfile.write(b"data: [DONE]\n\n")
            self.wfile.flush()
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
              stream=True, num_retries=0, timeout=15,
              max_input_tokens=32768, max_output_tokens=512)
    agent = Agent(llm=llm, tools=[], include_default_tools=[], mcp_config={})
    conversation = Conversation(agent=agent, workspace=str(workspace),
                                visualizer=None, token_callbacks=[on_token], max_iteration_per_run=3,
                                persistence_dir=home / "sessions", delete_on_close=False)
    async def exercise():
        conversation.send_message(CANCEL)
        task = asyncio.create_task(conversation.arun())
        try:
            assert await asyncio.to_thread(first_delta.wait, 10), "no live callback"
            assert not task.done() and not release.is_set()
            conversation.interrupt()
            done, _ = await asyncio.wait({task}, timeout=5)
            assert task in done, "interrupt did not settle active run before release"
            await task
            assert not release.is_set()
            assert conversation.state.execution_status.value == "paused"
            assert len(requests) == 1 and not errors, (len(requests), errors)
            print("OPENHANDS_INTERRUPT_SETTLED: paused before provider release", flush=True)
        finally:
            release.set()
            if not task.done():
                task.cancel()
                await asyncio.gather(task, return_exceptions=True)
        first_delta.clear()
        deltas.clear()
        conversation.send_message(PROMPT)
        await asyncio.wait_for(conversation.arun(), timeout=25)
        messages = [e for e in conversation.state.events if isinstance(e, MessageEvent)]
        observed = [(e.source, "".join(c.text for c in e.llm_message.content
                                      if isinstance(c, TextContent))) for e in messages]
        print("OPENHANDS_AFTER_INTERRUPT:", observed, flush=True)
        assert ("agent", ANSWER) in observed, observed
        assert conversation.state.execution_status.value == "finished"
        assert len(requests) == 2 and not errors, (len(requests), errors)
        assert "".join(deltas) == ANSWER, deltas
        print("OPENHANDS_CANCEL_PASS: active async interrupt before release, same conversation continues")

    asyncio.run(exercise())
finally:
    try:
        if conversation is not None:
            conversation.close()
    finally:
        server.shutdown()
        server.server_close()
        thread.join(timeout=5)
