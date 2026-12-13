"""Native task tool fixture; no real inference."""
import json
from http.server import ThreadingHTTPServer
from mock_provider import Fixture, Handler

PARENT = "ORVEXA_PARENT_ASSIGNMENT_764"
ASSIGNMENT = "ORVEXA_CHILD_ASSIGNMENT_832"
CHILD = "ORVEXA_CHILD_RESULT_951"
FINAL = "ORVEXA_PARENT_ACCEPTED_417"
CALL = "call_orvexa_child"
AGENT = "orvexa-worker"
DENIED = "orvexa-denied"
DENIAL_ASSIGNMENT = "ORVEXA_FORBIDDEN_ASSIGNMENT_738"


class DelegationFixture(Fixture):
    def __init__(self):
        super().__init__()
        self.RequestHandlerClass = DelegationHandler
        self.phases = []


class DelegationHandler(Handler):
    def do_POST(self):
        try:
            assert self.path == "/v1/chat/completions", self.path
            size = int(self.headers["Content-Length"])
            assert 0 < size <= 1024 * 1024
            data = json.loads(self.rfile.read(size))
            self.server.requests.append(data)
            assert data["model"] == "fixture" and data["stream"] is True
            messages = data["messages"]
            names = {t["function"]["name"] for t in data.get("tools", [])}
            last = messages[-1]
            last_text = json.dumps(last, ensure_ascii=False)
            if last["role"] == "tool" and last.get("tool_call_id") == CALL:
                assert DENIED in last_text, last
                assert any(word in last_text.lower() for word in ("disabled", "denied", "not available", "unknown agent", "not found", "not allowed")), last
                assert CHILD not in last_text, last
                assert names == {"task"}, names
                phase, answer = "parent-result", FINAL
            elif last["role"] == "user" and DENIAL_ASSIGNMENT in last_text:
                raise AssertionError("forbidden child reached inference")
            elif last["role"] == "user" and PARENT in last_text:
                assert names == {"task"}, names
                schema = next(t["function"]["parameters"] for t in data["tools"]
                              if t["function"]["name"] == "task")
                assert {"context", "tasks"} <= schema["properties"].keys(), schema
                phase, answer = "parent-dispatch", None
            else:
                raise AssertionError(("unexpected request", last, names))
            self.server.phases.append(phase)
            self.send_response(200)
            self.send_header("Content-Type", "text/event-stream")
            self.send_header("Cache-Control", "no-cache")
            self.end_headers()

            def chunk(delta, finish=None):
                body = {"id": "chatcmpl-" + phase, "object": "chat.completion.chunk",
                        "created": 1, "model": "fixture",
                        "choices": [{"index": 0, "delta": delta, "finish_reason": finish}]}
                self.wfile.write(("data: " + json.dumps(body) + "\n\n").encode())
                self.wfile.flush()

            chunk({"role": "assistant"})
            if answer is None:
                args = {"context": "Synthetic evaluation only.", "tasks": [
                    {"agent": DENIED, "name": "DeniedWorker", "task": DENIAL_ASSIGNMENT,
                     "solutionSpace": "Return the fixture result; no external actions."}]}
                chunk({"tool_calls": [{"index": 0, "id": CALL, "type": "function",
                                      "function": {"name": "task", "arguments": json.dumps(args)}}]})
                chunk({}, "tool_calls")
            else:
                chunk({"content": answer})
                chunk({}, "stop")
            self.wfile.write(b"data: [DONE]\n\n")
            self.wfile.flush()
        except Exception as exc:
            self.server.errors.append(repr(exc))
            print("OMP_DELEGATION_FIXTURE_ERROR:", repr(exc), flush=True)
            self.close_connection = True
