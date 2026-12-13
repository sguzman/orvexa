"""Tiny loopback-only OpenAI-compatible streaming fixture. No real inference."""
import json
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import threading

PROMPT = "Orvexa synthetic request: café 漢字"
PARTS = ("Synthetic ", "response: ", "café 漢字")
ANSWER = "".join(PARTS)
CANCEL_PROMPT = "Orvexa cancellation fixture"
CANCEL_PREFIX = "Waiting for cancellation"


class Fixture(ThreadingHTTPServer):
    daemon_threads = True

    def __init__(self):
        super().__init__(("127.0.0.1", 0), Handler)
        self.requests = []
        self.errors = []
        self.cancel_started = threading.Event()
        self.cancel_release = threading.Event()
        self.thread = threading.Thread(target=self.serve_forever, daemon=True)

    def __enter__(self):
        self.thread.start()
        return self

    def __exit__(self, *args):
        self.cancel_release.set()
        self.shutdown()
        self.server_close()
        self.thread.join(timeout=5)


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def do_GET(self):
        if self.path == "/v1/models":
            data = json.dumps({"object": "list", "data": [
                {"id": "fixture", "object": "model", "owned_by": "orvexa"}
            ]}).encode()
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)
        else:
            self.send_error(404)

    def do_POST(self):
        try:
            assert self.path == "/v1/chat/completions", self.path
            size = int(self.headers["Content-Length"])
            assert 0 < size <= 1024 * 1024
            data = json.loads(self.rfile.read(size))
            self.server.requests.append(data)
            assert data["model"] == "fixture"
            assert data["stream"] is True
            assert not data.get("tools"), "unexpected tools"
            last = json.dumps(data["messages"][-1], ensure_ascii=False)
            cancelling = CANCEL_PROMPT in last
            assert cancelling or PROMPT in last
            self.send_response(200)
            self.send_header("Content-Type", "text/event-stream")
            self.send_header("Cache-Control", "no-cache")
            self.end_headers()

            def chunk(delta, finish=None):
                body = {"id": "chatcmpl-orvexa", "object": "chat.completion.chunk",
                        "created": 1, "model": "fixture",
                        "choices": [{"index": 0, "delta": delta, "finish_reason": finish}]}
                self.wfile.write(("data: " + json.dumps(body, ensure_ascii=False) + "\n\n").encode())
                self.wfile.flush()

            chunk({"role": "assistant"})
            if cancelling:
                chunk({"content": CANCEL_PREFIX})
                self.server.cancel_started.set()
                # Never send successful completion before the client observes abort.
                if not self.server.cancel_release.wait(timeout=60):
                    raise TimeoutError("cancellation gate not released")
                return
            for part in PARTS:
                chunk({"content": part})
            chunk({}, "stop")
            self.wfile.write(b"data: [DONE]\n\n")
            self.wfile.flush()
        except Exception as exc:
            self.server.errors.append(repr(exc))
            self.close_connection = True
