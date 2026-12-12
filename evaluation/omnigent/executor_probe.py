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
