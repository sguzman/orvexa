"""Bounded synthetic OMP streaming smoke; evaluation-only."""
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
from mock_provider import Fixture, PROMPT, ANSWER, CANCEL_PROMPT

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
        contextWindow: 8192
        maxTokens: 512
""", encoding="utf-8")
    first, second = str(uuid.uuid4()), str(uuid.uuid4())
    args = [binary, "--model", "orvexa-fixture/fixture", "--mode", "rpc", "--no-ui", "--no-tools", "--no-extensions",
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

        def check_state(expected):
            data = request("get_state")
            assert data["sessionId"] == expected, data
            assert data["model"]["provider"] == "orvexa-fixture", data
            assert data["model"]["id"] == "fixture", data
            assert data["isStreaming"] is False, data
            assert data["messageCount"] == 0, data
            assert Path(data["sessionFile"]).resolve().is_relative_to(sessions.resolve()), data
            assert request("get_messages")["messages"] == []
            return data["sessionFile"]

        try:
            ready = receive(lambda f: f.get("type") == "ready")
            assert ready["protocolVersion"] == 1
            assert 2 in ready["supportedProtocolVersions"]
            # Keep v1: this probe exchanges only small frames and implements no v2 decoder.
            original = check_state(first)
            send_raw(b"{not-json}\n")
            bad = receive(lambda f: f.get("type") == "response" and f.get("command") == "parse")
            assert bad["success"] is False
            assert request("new_session", sessionId=second)["cancelled"] is False
            assert check_state(second) != original
            # Rejected request must leave the current empty conversation intact.
            request("open_session", ok=False, sessionId="invalid-id", sessionDir=str(sessions))
            requested_file = check_state(second)
            ident = str(uuid.uuid4())
            send_raw(json.dumps({"type": "prompt", "id": ident, "message": PROMPT},
                                ensure_ascii=False).encode() + b"\n")
            admission = receive(lambda f: f.get("type") == "response" and f.get("id") == ident)
            assert admission["success"] is True, admission
            # Wait for documented terminal prompt result, not merely admission.
            terminal = receive(lambda f: f.get("type") == "prompt_result" and f.get("id") == ident)
            assert terminal.get("status") == "completed", terminal
            transcript = request("get_messages")["messages"]
            assert len(transcript) == 2, transcript
            assert transcript[0]["role"] == "user", transcript
            assert transcript[1]["role"] == "assistant", transcript
            def message_text(message):
                content = message["content"]
                return content if isinstance(content, str) else "".join(
                    block["text"] for block in content if block.get("type") == "text")
            assert message_text(transcript[0]) == PROMPT, transcript
            assert message_text(transcript[1]) == ANSWER, transcript
            assert len(fixture.requests) == 1, fixture.requests
            assert not fixture.errors, fixture.errors
            proc.stdin.close()
            receive_eof()
            assert proc.wait(timeout=5) == 0
            print("OMP_SYNTHETIC_PASS: readiness, session isolation, exact Unicode prompt and response, one loopback provider request, EOF shutdown")
            # A genuinely new process must reconstruct the same completed transcript.
            reader.join(timeout=5)
            assert not reader.is_alive()
            proc.stdout.close()
            persisted = Path(requested_file)
            assert persisted.is_file() and persisted.stat().st_size > 0
            restart_args = args[:-2] + ["--resume", str(persisted)]
            proc = subprocess.Popen(restart_args, cwd=workspace, stdin=subprocess.PIPE,
                                    stdout=subprocess.PIPE, stderr=stderr,
                                    start_new_session=True)
            frames = queue.Queue(maxsize=256)
            reader = threading.Thread(target=drain, daemon=True)
            reader.start()
            receive(lambda f: f.get("type") == "ready")
            restored = request("get_state")
            assert restored["sessionId"] == second, restored
            assert Path(restored["sessionFile"]).resolve() == persisted.resolve(), restored
            assert restored["messageCount"] == 2, restored
            recovered = request("get_messages")["messages"]
            # Preserve strict equality until the exact discrepancy is known.
            # These are entirely synthetic messages; diagnostic output is safe.
            if recovered != transcript:
                print("OMP_RECOVERY_BEFORE:", json.dumps(transcript, ensure_ascii=False, sort_keys=True), flush=True)
                print("OMP_RECOVERY_AFTER:", json.dumps(recovered, ensure_ascii=False, sort_keys=True), flush=True)
            # Observed upstream restoration omits the zero-valued error identifier
            # on a successful assistant message. Allow only that exact omission.
            # All other fields, including nonzero error IDs, remain strict.
            expected = [dict(message) for message in transcript]
            for before, after in zip(expected, recovered, strict=True):
                if (before.get("role") == "assistant"
                        and before.get("stopReason") == "stop"
                        and type(before.get("errorId")) is int
                        and before["errorId"] == 0
                        and "errorId" not in after):
                    del before["errorId"]
            assert recovered == expected, "restored RPC message objects differ beyond permitted zero errorId omission"

            assert len(fixture.requests) == 1, fixture.requests
            assert not fixture.errors, fixture.errors
            print("OMP_RECOVERY_PASS: completed transcript restored without provider replay")
            # Abort only after the actual provider is inside a held-open stream.
            cancel_id = str(uuid.uuid4())
            send_raw(json.dumps({"type": "prompt", "id": cancel_id,
                                 "message": CANCEL_PROMPT}).encode() + b"\n")
            admission = receive(lambda f: f.get("type") == "response" and f.get("id") == cancel_id)
            assert admission["success"] is True, admission
            assert fixture.cancel_started.wait(timeout=TIMEOUT), "provider never entered cancellation gate"
            assert request("get_state")["isStreaming"] is True
            assert not fixture.cancel_release.is_set()
            request("abort")
            terminal = deferred_terminals.pop(cancel_id, None)
            if terminal is None:
                terminal = receive(lambda f: f.get("type") == "prompt_result" and f.get("id") == cancel_id)
            assert terminal["status"] == "aborted", terminal
            assert not fixture.cancel_release.is_set()
            fixture.cancel_release.set()
            assert request("get_state")["isStreaming"] is False
            assert len(fixture.requests) == 2, fixture.requests
            # Prove the same process remains usable for another inference.
            follow_id = str(uuid.uuid4())
            send_raw(json.dumps({"type": "prompt", "id": follow_id,
                                "message": PROMPT}, ensure_ascii=False).encode() + b"\n")
            admission = receive(lambda f: f.get("type") == "response" and f.get("id") == follow_id)
            assert admission["success"] is True, admission
            terminal = receive(lambda f: f.get("type") == "prompt_result" and f.get("id") == follow_id)
            assert terminal["status"] == "completed", terminal
            history = request("get_messages")["messages"]
            assert history[-1]["role"] == "assistant", history
            assert message_text(history[-1]) == ANSWER, history
            assert len(fixture.requests) == 3, fixture.requests
            assert not fixture.errors, fixture.errors
            proc.stdin.close()
            receive_eof()
            assert proc.wait(timeout=5) == 0
            print("OMP_CANCEL_PASS: active held provider stream aborted before release; subsequent prompt completed")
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
    with Fixture() as fixture:
        run(fixture)
