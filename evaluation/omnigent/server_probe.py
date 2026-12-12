"""Headless server lifecycle probe. Run only in an isolated network namespace."""
import asyncio
import io
import os
import tarfile
import signal
import socket
import subprocess
import sys
import time
from pathlib import Path
from tempfile import TemporaryDirectory
from urllib.request import urlopen

from omnigent_client import OmnigentClient

async def session_probe(port, phase, previous):
    async with OmnigentClient(base_url=f"http://127.0.0.1:{port}", timeout=10) as client:
        if phase == "initial":
            # Upload a trusted, parse-only fixture; no initial input or runner.
            team = Path(__file__).resolve().parent / "team"
            data = io.BytesIO()
            with tarfile.open(fileobj=data, mode="w:gz") as archive:
                for path in sorted(team.rglob("*.yaml")):
                    archive.add(path, arcname=str(path.relative_to(team)))
            one = await client.sessions.create(data.getvalue(), title="Orvexa probe A")
            two = await client.sessions.create(data.getvalue(), title="Orvexa probe B")
            assert one.id != two.id
            previous = [(one.id, one.agent_id, one.title), (two.id, two.agent_id, two.title)]
        assert previous is not None
        for identity, agent, title in previous:
            snapshot = await client.sessions.get(identity)
            assert (snapshot.id, snapshot.agent_id, snapshot.title) == (identity, agent, title)
            assert snapshot.items == []
        listed = await client.sessions.list()
        assert {identity for identity, _, _ in previous} <= {row.id for row in listed}
        print("SDK session metadata roundtrip passed:", phase, flush=True)
        return previous

assert len(sys.argv) == 3
cli = str(Path(sys.argv[1]).resolve())
# Refuse a namespace with a non-loopback network interface.
namespace = os.readlink("/proc/self/ns/net")
interfaces = {name for _, name in socket.if_nameindex()}
assert namespace != sys.argv[2], "network namespace was not changed"
assert interfaces == {"lo"}, f"unexpected network interfaces: {sorted(interfaces)}"
print("Distinct network namespace and loopback-only interfaces verified", flush=True)
with TemporaryDirectory(prefix="omnigent-server-probe-") as directory:
    root = Path(directory)
    env = {"HOME": directory, "PATH": "/usr/bin:/bin",
           "XDG_CONFIG_HOME": str(root / "config"),
           "XDG_DATA_HOME": str(root / "data"),
           "XDG_CACHE_HOME": str(root / "cache"),
           "XDG_STATE_HOME": str(root / "state"),
           "OMNIGENT_AUTH_ENABLED": "0"}
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        port = sock.getsockname()[1]
    args = [cli, "server", "--host", "127.0.0.1", "--port", str(port),
            "--no-open", "--database-uri", "sqlite:///" + str(root / "probe.db"),
            "--artifact-location", str(root / "artifacts")]
    previous = None
    for phase in ("initial", "restart"):
        with (root / (phase + ".log")).open("wb") as log:
            process = subprocess.Popen(args, env=env, cwd=root, stdout=log,
                                       stderr=subprocess.STDOUT, start_new_session=True)
            try:
                deadline = time.monotonic() + 45
                while time.monotonic() < deadline:
                    if process.poll() is not None:
                        raise RuntimeError("server exited before health: " + str(process.returncode))
                    try:
                        with urlopen(f"http://127.0.0.1:{port}/health", timeout=1) as response:
                            if response.status == 200:
                                print("Headless health passed:", phase, flush=True)
                                break
                    except OSError:
                        pass
                    time.sleep(0.25)
                else:
                    raise RuntimeError("health timeout")
                previous = asyncio.run(asyncio.wait_for(session_probe(port, phase, previous), 40))
            finally:
                if process.poll() is None:
                    os.killpg(process.pid, signal.SIGTERM)
                    try:
                        process.wait(timeout=10)
                    except subprocess.TimeoutExpired:
                        os.killpg(process.pid, signal.SIGKILL)
                        process.wait(timeout=5)
                        raise RuntimeError("server required forced termination")
        assert (root / "probe.db").is_file()
    print("Headless startup, restart and SDK session metadata verified; no prompts dispatched")
