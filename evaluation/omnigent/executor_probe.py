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
