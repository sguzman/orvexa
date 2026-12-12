"""Exercise the real upstream executor against its pinned mock provider."""
import asyncio
import os
import socket
import subprocess
import sys
import time
from pathlib import Path
from tempfile import TemporaryDirectory

import httpx
from openai import AsyncOpenAI
from omnigent.inner.executor import ExecutorConfig, ExecutorError, TextChunk, TurnComplete
from omnigent.inner.openai_agents_sdk_executor import OpenAIAgentsSDKExecutor

PROMPT = "Orvexa synthetic prompt: λ 日本語"
ANSWER = "First λ line.\nSecond 日本語 line."

async def exercise(url):
    async with httpx.AsyncClient(base_url=url, trust_env=False, timeout=10) as http:
        response = await http.post("/mock/configure", json={
            "key": "gpt-5.4",
            "responses": [{"text": ANSWER, "stream": True, "chunk_delay": 0.02}],
        })
        response.raise_for_status()
        async with AsyncOpenAI(base_url=url + "/v1", api_key="mock-only",
                               max_retries=0) as provider:
            executor = OpenAIAgentsSDKExecutor(client=provider, model="gpt-5.4")
            chunks = []
            completions = []
            try:
                async for event in executor.run_turn(
                    [{"role": "user", "content": PROMPT, "session_id": "orvexa-probe"}],
                    [], "Synthetic test. No tools.",
                    ExecutorConfig(model="gpt-5.4", extra={"max_turns": 1}),
                ):
                    if isinstance(event, ExecutorError):
                        raise RuntimeError("Executor error: " + event.message)
                    if isinstance(event, TextChunk):
                        assert not completions
                        chunks.append(event.text)
                    if isinstance(event, TurnComplete):
                        completions.append(event.response)
            finally:
                await executor.close()
            assert len(chunks) > 1, repr(chunks)
            assert "".join(chunks) == ANSWER, repr(chunks)
            assert completions == [ANSWER], repr(completions)
        requests = (await http.get("/mock/requests")).json()["requests"]
        assert len(requests) == 1, len(requests)
        assert PROMPT in str(requests[0])
    print("Real Omnigent executor: exact Unicode streaming and terminal result passed", flush=True)

async def cli_probe(url, root, env):
    # Public CLI one-shot, patterned after upstream's pinned per-harness E2E.
    # --no-session intentionally exercises only the ephemeral path.
    model = "mock-harness-orvexa-cli"
    prompt = "Orvexa public CLI synthetic prompt"
    answer = "Orvexa CLI result λ 日本語"
    async with httpx.AsyncClient(base_url=url, trust_env=False, timeout=10) as http:
        (await http.post("/mock/reset")).raise_for_status()
        (await http.post("/mock/configure", json={
            "key": model, "responses": [{"text": answer, "stream": True}],
        })).raise_for_status()
        fixture = root / "cli-agent.yaml"
        fixture.write_text("name: orvexa-cli-probe\\nprompt: Reply to the synthetic prompt. No tools.\\n".replace("\\n", "\n"), encoding="utf-8")
        cli_env = {**env, "OPENAI_BASE_URL": url + "/v1",
                   "OPENAI_API_KEY": "mock-only", "OMNIGENT_AUTH_ENABLED": "0"}
        result = await asyncio.to_thread(
            subprocess.run,
            [sys.executable, "-m", "omnigent", "run", str(fixture),
             "--model", model, "--harness", "openai-agents",
             "-p", prompt, "--no-log", "--no-session"],
            cwd=root, env=cli_env, capture_output=True, text=True, timeout=90,
        )
        assert result.returncode == 0, (result.returncode, result.stderr[-4000:])
        assert answer in result.stdout, repr(result.stdout[-4000:])
        requests = (await http.get("/mock/requests")).json()["requests"]
        assert any(prompt in str(request) and request.get("model") == model
                   for request in requests), requests
    print("Public CLI synthetic one-shot passed", flush=True)


async def persistent_probe(url, root, env):
    model = "mock-harness-orvexa-persistent"
    prompt = "Orvexa persistent synthetic prompt"
    answer = "Orvexa persistent result λ 日本語"
    from omnigent_client import OmnigentClient
    async with httpx.AsyncClient(base_url=url, trust_env=False, timeout=10) as http:
        (await http.post("/mock/reset")).raise_for_status()
        (await http.post("/mock/configure", json={
            "key": model, "match": prompt,
            "responses": [{"text": answer, "stream": True}],
        })).raise_for_status()
        fixture = root / "persistent-agent.yaml"
        fixture.write_text("name: orvexa-persistent-probe\\nprompt: Reply to the synthetic prompt. No tools.\\n".replace("\\n", "\n"), encoding="utf-8")
        # Explicit independent HOME and mock credentials. The managed CLI server
        # is allowed to persist only within this disposable evaluation directory.
        cli_env = {**env, "OPENAI_BASE_URL": url + "/v1",
                   "OPENAI_API_KEY": "mock-only", "OMNIGENT_AUTH_ENABLED": "0",
                   "OMNIGENT_ACCOUNTS_AUTO_OPEN": "0"}
        command = [sys.executable, "-m", "omnigent"]
        try:
            result = await asyncio.to_thread(
                subprocess.run,
                command + ["run", str(fixture), "--model", model,
                           "--harness", "openai-agents", "-p", prompt, "--no-log"],
                cwd=root, env=cli_env, capture_output=True, text=True, timeout=120,
            )
            assert result.returncode == 0, (result.returncode, result.stderr[-4000:])
            assert answer in result.stdout, repr(result.stdout[-4000:])
            # Read the managed endpoint through the pinned upstream helper,
            # in a separate process so its HOME-derived paths are correct.
            endpoint = await asyncio.to_thread(
                subprocess.run,
                [sys.executable, "-c",
                 "from omnigent.host.local_server import local_server_url_if_healthy; print(local_server_url_if_healthy() or '')"],
                cwd=root, env=cli_env, capture_output=True, text=True, timeout=10,
            )
            endpoint.check_returncode()
            base = endpoint.stdout.strip()
            assert base.startswith("http://127.0.0.1:"), repr(base)
            async with OmnigentClient(base_url=base, timeout=10) as client:
                rows = await client.sessions.list()
                matches = []
                for row in rows:
                    snapshot = await client.sessions.get(row.id)
                    if answer in str(snapshot.items):
                        matches.append(snapshot)
                assert len(matches) == 1, len(matches)
                assert prompt in str(matches[0].items)
                assert matches[0].items
                session_id = matches[0].id
                agent_id = matches[0].agent_id
                original_items = matches[0].items
            captured = (await http.get("/mock/requests")).json()["requests"]
            assert any(prompt in str(request) and request.get("model") == model
                       for request in captured), captured
            print("Persistent CLI execution and SDK transcript readback passed", flush=True)
            before = (await http.get("/stats")).json()["request_count"]
            stopped = await asyncio.to_thread(
                subprocess.run, command + ["stop"], cwd=root, env=cli_env,
                capture_output=True, text=True, timeout=30,
            )
            assert stopped.returncode == 0, stopped.stderr[-4000:]
            down = await asyncio.to_thread(
                subprocess.run,
                [sys.executable, "-c",
                 "from omnigent.host.local_server import local_server_url_if_healthy; print(local_server_url_if_healthy() or '')"],
                cwd=root, env=cli_env, capture_output=True, text=True, timeout=10,
            )
            down.check_returncode()
            assert down.stdout.strip() == "", repr(down.stdout)
            started = await asyncio.to_thread(
                subprocess.run, command + ["server", "--background", "--no-open"],
                cwd=root, env=cli_env, capture_output=True, text=True, timeout=90,
            )
            assert started.returncode == 0, started.stderr[-4000:]
            endpoint = await asyncio.to_thread(
                subprocess.run,
                [sys.executable, "-c",
                 "from omnigent.host.local_server import local_server_url_if_healthy; print(local_server_url_if_healthy() or '')"],
                cwd=root, env=cli_env, capture_output=True, text=True, timeout=10,
            )
            endpoint.check_returncode()
            base = endpoint.stdout.strip()
            assert base.startswith("http://127.0.0.1:"), repr(base)
            async with OmnigentClient(base_url=base, timeout=10) as client:
                snapshot = await client.sessions.get(session_id)
                assert snapshot.id == session_id and snapshot.agent_id == agent_id
                assert snapshot.items == original_items, "transcript changed across restart"
                assert session_id in {row.id for row in await client.sessions.list()}
            after = (await http.get("/stats")).json()["request_count"]
            assert after == before, "restart or readback caused provider dispatch"
            print("Completed transcript exact snapshot recovery after managed restart passed", flush=True)
        finally:
            cleanup = await asyncio.to_thread(
                subprocess.run, command + ["stop"], cwd=root, env=cli_env,
                capture_output=True, text=True, timeout=30,
            )
            assert cleanup.returncode == 0, cleanup.stderr[-4000:]


async def delegation_probe(url, root, env):
    """Use a CLI-created session, then dispatch through the public SDK."""
    import json
    import yaml
    from omnigent_client import OmnigentClient

    parent_model = "mock-orvexa-director"
    child_model = "mock-orvexa-worker"
    seed = "ORVEXA_SEED"
    task = "ORVEXA_DELEGATE"
    child_task = "ORVEXA_WORKER_TASK"
    child_answer = "ORVEXA_WORKER_RESULT"
    command = [sys.executable, "-m", "omnigent"]
    cli_env = {**env, "OPENAI_BASE_URL": url + "/v1",
               "OPENAI_API_KEY": "mock-only", "OMNIGENT_AUTH_ENABLED": "0",
               "OMNIGENT_ACCOUNTS_AUTO_OPEN": "0"}
    def agent_executor(model):
        return {"harness": "openai-agents", "model": model,
                "auth": {"type": "api_key", "api_key": "mock-only",
                         "base_url": url + "/v1"}}
    config = {
        "name": "orvexa-delegation-probe",
        "prompt": "Synthetic director; delegate only to the declared worker.",
        "executor": agent_executor(parent_model),
        "policies": {"spawn_bounds": {"type": "function",
            "function": {"path": "omnigent.policies.builtins.orchestration.spawn_bounds",
                         "arguments": {"max_dispatches_per_turn": 1}}}},
        "tools": {"worker": {"type": "agent",
                             "description": "Synthetic worker",
                             "executor": agent_executor(child_model),
                             "prompt": "Synthetic worker. No external tools."}},
    }
    fixture = root / "delegation.yaml"
    fixture.write_text(yaml.safe_dump(config), encoding="utf-8")
    async with httpx.AsyncClient(base_url=url, trust_env=False, timeout=10) as http:
        (await http.post("/mock/reset")).raise_for_status()
        (await http.post("/mock/configure", json={
            "key": parent_model, "responses": [{"text": "ORVEXA_SEED_OK"}],
        })).raise_for_status()
        try:
            result = await asyncio.to_thread(
                subprocess.run, command + ["run", str(fixture), "-p", seed, "--no-log"],
                cwd=root, env=cli_env, capture_output=True, text=True, timeout=120)
            assert result.returncode == 0, result.stderr[-4000:]
            assert "ORVEXA_SEED_OK" in result.stdout, result.stdout[-4000:]
            endpoint = await asyncio.to_thread(
                subprocess.run, [sys.executable, "-c",
                 "from omnigent.host.local_server import local_server_url_if_healthy; print(local_server_url_if_healthy() or '')"],
                cwd=root, env=cli_env, capture_output=True, text=True, timeout=10)
            endpoint.check_returncode()
            base = endpoint.stdout.strip()
            assert base.startswith("http://127.0.0.1:")
            (await http.post("/mock/reset")).raise_for_status()
            (await http.post("/mock/configure", json={
                "key": parent_model, "responses": [
                    {"tool_calls": [{"call_id": "orvexa-dispatch-1",
                                     "name": "sys_session_send",
                                     "arguments": json.dumps({"agent": "worker",
                                         "title": "worker-task", "args": child_task})}]},
                    {"text": "ORVEXA_DISPATCHED"},
                    {"tool_calls": [{"call_id": "orvexa-inbox-1",
                                     "name": "sys_read_inbox", "arguments": "{}"}]},
                    {"text": "ORVEXA_PARENT_WAKE"},
                ],
            })).raise_for_status()
            (await http.post("/mock/set_fallback", json={
                "key": parent_model, "text": "ORVEXA_PARENT_WAKE",
            })).raise_for_status()
            (await http.post("/mock/configure", json={
                "key": child_model, "responses": [{"text": child_answer}],
            })).raise_for_status()
            async with OmnigentClient(base_url=base, timeout=60) as client:
                parents = []
                for row in await client.sessions.list():
                    snapshot = await client.sessions.get(row.id)
                    if snapshot.agent_name == config["name"] and "ORVEXA_SEED_OK" in str(snapshot.items):
                        parents.append(snapshot.id)
                assert len(parents) == 1, parents
                parent = parents[0]
                ack = await client.sessions.post_event(parent, {
                    "type": "message", "data": {"role": "user",
                        "content": [{"type": "input_text", "text": task}]}})
                assert ack.get("item_id"), ack
                deadline = time.monotonic() + 120
                while time.monotonic() < deadline:
                    snapshot = await client.sessions.get(parent)
                    children = []
                    for row in await client.sessions.list(kind="sub_agent"):
                        child = await client.sessions.get(row.id)
                        if child.parent_session_id == parent:
                            children.append(child)
                    assert len(children) <= 1, "unexpected duplicate child"
                    captured = (await http.get("/mock/requests")).json()["requests"]
                    worker_calls = [req for req in captured if req.get("model") == child_model
                                    and child_task in str(req)]
                    parent_received = any(req.get("model") == parent_model and child_answer in str(req)
                                          for req in captured)
                    inbox_outputs = [item for item in snapshot.items
                                     if item.get("type") == "function_call_output"
                                     and item.get("data", {}).get("call_id") == "orvexa-inbox-1"]
                    if (len(children) == 1 and child_answer in str(children[0].items)
                            and any(child_answer in str(item) for item in inbox_outputs)
                            and worker_calls and parent_received
                            and snapshot.status == "idle"):
                        assert children[0].id != parent
                        print("Actual worker dispatch, independent model routing and parent result delivery passed", flush=True)
                        break
                    await asyncio.sleep(0.5)
                else:
                    raise AssertionError("delegation did not settle: " + repr({
                        "parent_status": snapshot.status, "children": [(c.id, c.status, c.items) for c in children],
                        "worker_calls": len(worker_calls), "parent_received": parent_received,
                        "parent_items": snapshot.items[-12:],
                        "captured_models": [req.get("model") for req in captured],
                    })[-12000:])

                # Interrupt a genuinely in-flight provider request, not an idle session.
                held_prompt = "ORVEXA_INTERRUPT_HELD"
                late_answer = "ORVEXA_MUST_NOT_COMMIT_LATE"
                next_prompt = "ORVEXA_AFTER_INTERRUPT"
                next_answer = "ORVEXA_RECOVERED_AFTER_INTERRUPT"
                (await http.post("/mock/reset")).raise_for_status()
                (await http.post("/mock/configure", json={
                    "key": parent_model,
                    "responses": [{"text": late_answer, "block": True},
                                  {"text": next_answer}],
                })).raise_for_status()
                async def send(text):
                    ack = await client.sessions.post_event(parent, {
                        "type": "message", "data": {"role": "user",
                            "content": [{"type": "input_text", "text": text}]}})
                    assert ack.get("item_id"), ack
                await send(held_prompt)
                deadline = time.monotonic() + 40
                while time.monotonic() < deadline:
                    gate = await http.get("/gate/pending")
                    gate.raise_for_status()
                    if gate.json()["pending"]:
                        break
                    await asyncio.sleep(0.2)
                else:
                    raise AssertionError("provider never held interrupt test request")
                try:
                    await client.sessions.interrupt(parent)
                finally:
                    (await http.post("/gate/release")).raise_for_status()
                deadline = time.monotonic() + 40
                while time.monotonic() < deadline:
                    snap = await client.sessions.get(parent)
                    assert late_answer not in str(snap.items), "late response committed"
                    if snap.status == "idle":
                        break
                    await asyncio.sleep(0.2)
                else:
                    raise AssertionError("interrupt did not settle: " + snap.status)
                await send(next_prompt)
                deadline = time.monotonic() + 60
                while time.monotonic() < deadline:
                    snap = await client.sessions.get(parent)
                    assert late_answer not in str(snap.items), "late response committed"
                    if next_answer in str(snap.items) and snap.status == "idle":
                        break
                    await asyncio.sleep(0.2)
                else:
                    raise AssertionError("post-interrupt turn did not complete: " + str(snap.items)[-3000:])
                calls = (await http.get("/mock/requests")).json()["requests"]
                assert any(held_prompt in str(req) and req.get("model") == parent_model for req in calls)
                assert any(next_prompt in str(req) and req.get("model") == parent_model for req in calls)
                print("In-flight SDK interrupt, late-result rejection and subsequent turn passed", flush=True)

                # The policy must deny the second dispatch in the same turn,
                # before a child or provider request can materialize.
                (await http.post("/mock/reset")).raise_for_status()
                allowed = "ORVEXA_BOUND_ALLOWED"
                denied = "ORVEXA_BOUND_DENIED"
                def dispatch(call_id, title, task_text):
                    return {"tool_calls": [{"call_id": call_id,
                        "name": "sys_session_send",
                        "arguments": json.dumps({"agent": "worker",
                            "title": title, "args": task_text})}]}
                (await http.post("/mock/configure", json={
                    "key": parent_model, "responses": [
                        dispatch("bound-allow", "bound-allowed", allowed),
                        dispatch("bound-deny", "bound-denied", denied),
                        {"text": "ORVEXA_BOUND_PARENT_DONE"},
                    ],
                })).raise_for_status()
                (await http.post("/mock/set_fallback", json={
                    "key": parent_model, "text": "ORVEXA_BOUND_WAKE",
                })).raise_for_status()
                (await http.post("/mock/configure", json={
                    "key": child_model, "responses": [
                        {"text": "ORVEXA_BOUND_WORKER_DONE", "block": True}],
                })).raise_for_status()
                try:
                    await send("ORVEXA_TEST_DISPATCH_BOUND")
                    deadline = time.monotonic() + 60
                    while time.monotonic() < deadline:
                        snap = await client.sessions.get(parent)
                        outputs = {item.get("data", {}).get("call_id"):
                                   str(item.get("data", {}).get("output"))
                                   for item in snap.items
                                   if item.get("type") == "function_call_output"}
                        if "bound-deny" in outputs and "bound-allow" in outputs:
                            assert "Exceeded 1 worker dispatches this turn" in outputs["bound-deny"], outputs
                            assert json.loads(outputs["bound-allow"])["status"] == "launching", outputs
                            break
                        await asyncio.sleep(0.25)
                    else:
                        raise AssertionError("dispatch bound not observed: " + str(snap.items)[-5000:])
                    # The allowed child starts asynchronously. Do not release
                    # before the provider confirms a pending gate.
                    deadline = time.monotonic() + 40
                    while time.monotonic() < deadline:
                        pending = await http.get("/gate/pending")
                        pending.raise_for_status()
                        if pending.json()["pending"]:
                            break
                        await asyncio.sleep(0.2)
                    else:
                        raise AssertionError("allowed worker never reached provider gate")
                finally:
                    released = await http.post("/gate/release")
                    released.raise_for_status()
                assert released.json()["released"], "no pending worker gate released"
                deadline = time.monotonic() + 60
                while time.monotonic() < deadline:
                    snap = await client.sessions.get(parent)
                    related = []
                    for row in await client.sessions.list(kind="sub_agent"):
                        child = await client.sessions.get(row.id)
                        if child.parent_session_id == parent:
                            related.append(child)
                    calls = (await http.get("/mock/requests")).json()["requests"]
                    assert not any(denied in str(req) for req in calls
                                   if req.get("model") == child_model), "denied worker executed"
                    assert len(related) <= 2, "policy allowed extra child"
                    if len(related) == 2 and any(
                            "ORVEXA_BOUND_WORKER_DONE" in str(child.items) for child in related
                        ) and snap.status == "idle":
                        assert any(allowed in str(req) for req in calls if req.get("model") == child_model)
                        break
                    await asyncio.sleep(0.25)
                else:
                    raise AssertionError("bounded dispatch did not settle: " + repr({"status": snap.status, "children": [(c.id, c.status, c.items) for c in related], "models": [req.get("model") for req in calls], "parent": snap.items[-8:]})[-12000:])
                print("Dispatch policy cap enforced; denied worker never executed", flush=True)
        finally:
            cleanup = await asyncio.to_thread(
                subprocess.run, command + ["stop"], cwd=root, env=cli_env,
                capture_output=True, text=True, timeout=30)
            assert cleanup.returncode == 0, cleanup.stderr[-4000:]


def main():
    assert len(sys.argv) == 3
    assert os.readlink("/proc/self/ns/net") != sys.argv[2]
    assert {name for _, name in socket.if_nameindex()} == {"lo"}
    mock = str(Path(sys.argv[1]).resolve())
    with TemporaryDirectory(prefix="orvexa-mock-") as directory:
        env = {"HOME": directory, "PATH": "/usr/bin:/bin",
               "XDG_CONFIG_HOME": directory + "/config",
               "XDG_DATA_HOME": directory + "/data",
               "XDG_CACHE_HOME": directory + "/cache",
               "XDG_STATE_HOME": directory + "/state"}
        with socket.socket() as sock:
            sock.bind(("127.0.0.1", 0))
            port = sock.getsockname()[1]
        url = f"http://127.0.0.1:{port}"
        process = subprocess.Popen([sys.executable, mock, str(port)], cwd=directory, env=env)
        try:
            with httpx.Client(base_url=url, trust_env=False, timeout=1) as http:
                deadline = time.monotonic() + 15
                while time.monotonic() < deadline and process.poll() is None:
                    try:
                        if http.get("/stats").status_code == 200:
                            break
                    except httpx.TransportError:
                        pass
                    time.sleep(0.1)
                else:
                    raise RuntimeError("mock provider startup failed")
            asyncio.run(asyncio.wait_for(exercise(url), 40))
            asyncio.run(cli_probe(url, Path(directory), env))
            asyncio.run(persistent_probe(url, Path(directory), env))
            asyncio.run(delegation_probe(url, Path(directory), env))
        finally:
            if process.poll() is None:
                process.terminate()
                try:
                    process.wait(timeout=5)
                except subprocess.TimeoutExpired:
                    process.kill()
                    process.wait(timeout=5)
                    raise RuntimeError("mock provider required forced termination")

if __name__ == "__main__":
    main()
