"""Native blocking subagent evaluation; not a production adapter."""
import json
import os
from pathlib import Path
import queue
import signal
import socket
import subprocess
import sys
import tempfile
import threading
import time
import uuid
from delegation_provider import DelegationFixture, PARENT, ASSIGNMENT, CHILD, FINAL, CALL, AGENT

MAX_FRAME = 1024 * 1024
TIMEOUT = 45


def run(fixture):
    binary, host_net = sys.argv[1:]
    assert os.readlink("/proc/self/ns/net") != host_net
    assert {name for _, name in socket.if_nameindex()} == {"lo"}
    home = Path(os.environ["HOME"])
    assert home.is_dir() and home.stat().st_mode & 0o077 == 0
    assert not any(k.endswith(("_API_KEY", "_TOKEN")) for k in os.environ)
    version = subprocess.run([binary, "--version"], cwd=home, capture_output=True,
                             text=True, timeout=30, check=True)
    assert "19.5.1" in version.stdout, version.stdout
    workspace = home / "workspace"
    sessions = home / "sessions"
    workspace.mkdir()
    sessions.mkdir()
    port = fixture.server_address[1]
    config = home / ".omp" / "agent"
    config.mkdir(parents=True, exist_ok=True)
    (config / "models.yml").write_text(
        f"""providers:
  orvexa-fixture:
    baseUrl: http://127.0.0.1:{port}/v1
    api: openai-completions
    apiKey: orvexa-synthetic-not-a-secret
    models:
      - id: fixture
        name: Orvexa fixture
        reasoning: false
        input: [text]
        cost: {{input: 0, output: 0, cacheRead: 0, cacheWrite: 0}}
        contextWindow: 32768
        maxTokens: 512
""", encoding="utf-8")
    (config / "config.yml").write_text("""task:
  batch: true
  steps: false
  structured: false
  speculativeLaunch: false
  maxRecursionDepth: 1
  maxConcurrency: 1
  workerThreads: 0
  crossInstance: false
  peerMessaging: false
  isolation:
    enabled: false
memory:
  backend: off
dev:
  autoqa: false
  autoqaConsent: denied
""", encoding="utf-8")
    agents = config / "agents"
    agents.mkdir()
    (agents / "orvexa-worker.md").write_text("""---
name: orvexa-worker
description: Synthetic evaluation worker
model: orvexa-fixture/fixture
blocking: true
tools: []
mcp: none
spawns: []
memory: false
skills: []
---
Return the synthetic assignment result without tools.
""", encoding="utf-8")
    first = str(uuid.uuid4())
    args = [binary, "--model", "orvexa-fixture/fixture", "--mode", "rpc", "--no-ui", "--tools", "task", "--no-extensions",
            "--no-skills", "--no-context-files", "--no-rules", "--no-title",
            "--session-dir", str(sessions), "--session-id", first]
    with tempfile.TemporaryFile() as stderr:
        proc = subprocess.Popen(args, cwd=workspace, stdin=subprocess.PIPE,
                                stdout=subprocess.PIPE, stderr=stderr,
                                start_new_session=True)
        frames = queue.Queue(maxsize=256)

        def drain():
            try:
                while True:
                    raw = proc.stdout.readline(MAX_FRAME + 1)
                    if not raw:
                        frames.put(None, timeout=TIMEOUT)
                        return
                    if len(raw) > MAX_FRAME or not raw.endswith(b"\n"):
                        raise ValueError("oversize or incomplete RPC frame")
                    obj = json.loads(raw)
                    if not isinstance(obj, dict):
                        raise ValueError("non-object RPC frame")
                    frames.put(obj, timeout=TIMEOUT)
            except Exception as exc:
                try:
                    frames.put(exc, timeout=1)
                except queue.Full:
                    pass

        reader = threading.Thread(target=drain, daemon=True)
        reader.start()

        deferred_terminals = {}
        lifecycle = []
        child_events = []

        def receive(predicate):
            deadline = time.monotonic() + TIMEOUT
            while True:
                left = deadline - time.monotonic()
                if left <= 0:
                    raise TimeoutError("RPC deadline")
                frame = frames.get(timeout=left)
                if frame is None:
                    raise RuntimeError("RPC exited before expected response")
                if isinstance(frame, Exception):
                    raise frame
                if frame.get("type") in {"host_tool_call",
                                         "host_uri_request", "extension_ui_request",
                                         "rpc_frame_error"}:
                    raise AssertionError("unexpected active execution: " + frame["type"])
                if frame.get("type") == "subagent_lifecycle":
                    lifecycle.append(frame["payload"])
                if frame.get("type") == "subagent_event":
                    child_events.append(frame["payload"])
                if predicate(frame):
                    return frame
                if frame.get("type") == "prompt_result":
                    deferred_terminals[frame.get("id")] = frame

        def receive_eof():
            # Drain to EOF, not just process exit, to test documented graceful shutdown.
            deadline = time.monotonic() + TIMEOUT
            while True:
                left = deadline - time.monotonic()
                if left <= 0:
                    raise TimeoutError("RPC shutdown deadline")
                item = frames.get(timeout=left)
                if item is None:
                    break
                if isinstance(item, Exception):
                    raise item
                assert item.get("type") not in {"agent_start", "host_tool_call",
                                                 "host_uri_request", "rpc_frame_error"}, item

        def send_raw(raw):
            proc.stdin.write(raw)
            proc.stdin.flush()

        def request(kind, ok=True, **payload):
            ident = str(uuid.uuid4())
            send_raw(json.dumps({"type": kind, "id": ident, **payload}).encode() + b"\n")
            frame = receive(lambda f: f.get("type") == "response" and f.get("id") == ident)
            assert frame.get("command") == kind, frame
            assert frame.get("success") is ok, frame
            return frame.get("data")

        try:
            receive(lambda f: f.get("type") == "ready")
            state = request("get_state")
            assert state["sessionId"] == first, state
            request("set_subagent_subscription", level="events")
            ident = str(uuid.uuid4())
            send_raw(json.dumps({"type": "prompt", "id": ident, "message": PARENT}).encode() + b"\n")
            admission = receive(lambda f: f.get("type") == "response" and f.get("id") == ident)
            assert admission["success"] is True, admission
            terminal = receive(lambda f: f.get("type") == "prompt_result" and f.get("id") == ident)
            assert terminal["status"] == "completed", terminal
            history = request("get_messages")["messages"]
            print("OMP_PARENT_HISTORY:", json.dumps(history, ensure_ascii=False), flush=True)
            assert history[-1]["role"] == "assistant"
            assert FINAL in json.dumps(history[-1]["content"])
            assert any(m["role"] == "toolResult" and CHILD in json.dumps(m)
                       for m in history), history
            children = request("get_subagents")["subagents"]
            print("OMP_CHILD_REGISTRY:", json.dumps(children), flush=True)
            # Upstream RPC roster is live-only; terminal lifecycle removes the
            # worker but retains its registered transcript reference.
            print("OMP_CHILD_LIFECYCLE:", json.dumps(lifecycle), flush=True)
            assert children == [], children
            started = [e for e in lifecycle if e["status"] == "started"]
            completed = [e for e in lifecycle if e["status"] == "completed"]
            assert len(started) == len(completed) == 1, lifecycle
            assert started[0]["id"] == completed[0]["id"] == "FixtureWorker", lifecycle
            assert started[0]["agent"] == AGENT, lifecycle
            assert started[0]["parentToolCallId"] == CALL, lifecycle
            child = request("get_subagent_messages", subagentId=started[0]["id"])
            print("OMP_CHILD_TRANSCRIPT:", json.dumps(child["messages"]), flush=True)
            assert any(m["role"] == "assistant" and CHILD in json.dumps(m["content"])
                       for m in child["messages"]), child
            assert child_events, child_events
            assert fixture.phases == ["parent-dispatch", "child", "parent-result"], fixture.phases
            assert len(fixture.requests) == 3 and not fixture.errors, fixture.errors
            proc.stdin.close()
            receive_eof()
            assert proc.wait(timeout=5) == 0
            print("OMP_DELEGATION_PASS: native blocking child, result returned to parent, registered transcript and events")
        except Exception:
            stderr.seek(0, os.SEEK_END)
            stderr.seek(max(0, stderr.tell() - 8192))
            print(stderr.read().decode(errors="replace"), file=sys.stderr)
            raise
        finally:
            if proc.poll() is None:
                os.killpg(proc.pid, signal.SIGKILL)
                proc.wait(timeout=5)


if __name__ == "__main__":
    with DelegationFixture() as fixture:
        run(fixture)
