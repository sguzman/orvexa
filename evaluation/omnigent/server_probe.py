"""Headless server lifecycle probe. Run only in an isolated network namespace."""
import os
import signal
import socket
import subprocess
import sys
import time
from pathlib import Path
from tempfile import TemporaryDirectory
from urllib.request import urlopen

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
           "XDG_STATE_HOME": str(root / "state")}
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        port = sock.getsockname()[1]
    args = [cli, "server", "--host", "127.0.0.1", "--port", str(port),
            "--no-open", "--database-uri", "sqlite:///" + str(root / "probe.db"),
            "--artifact-location", str(root / "artifacts")]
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
    print("Headless startup, restart and database presence verified; no agents dispatched")
