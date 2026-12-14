"""Coordinate one r13 capture on an already running debug Windows desktop."""
import argparse
import base64
import hashlib
import json
from pathlib import Path
import queue
import subprocess
import sys
import threading
import time
import uuid

HERE = Path(__file__).resolve().parent
GIT = Path("C:/Program Files/Git/usr/bin")
OPTIONS = ["-o", "HostKeyAlias=192.0.2.1", "-o", "StrictHostKeyChecking=yes",
           "-o", "BatchMode=yes", "-o", "ConnectTimeout=5", "-o", "ServerAliveInterval=0",
           "-i", "C:/elish-pc/secrets/elish_ed25519"]
PEER = "user@192.0.2.1"


def publish(path, payload):
    tmp = path.with_suffix(".tmp")
    tmp.write_bytes(payload)
    tmp.replace(path)


def observe(relay, watcher, out, timeout=240):
    lines = queue.Queue()

    def read_lines():
        try:
            for line in relay.stdout:
                lines.put(line.rstrip())
        finally:
            lines.put(None)

    threading.Thread(target=read_lines, daemon=True).start()
    deadline = time.monotonic() + timeout
    with (out / "relay.log").open("w", encoding="ascii") as log:
        while time.monotonic() < deadline:
            try:
                line = lines.get(timeout=0.2)
            except queue.Empty:
                if watcher.poll() is not None and not (out / "first-gap.txt").exists():
                    raise RuntimeError("KD observer ended before the probe result")
                continue
            if line is None:
                raise RuntimeError("Relay closed without capture result")
            print(line, file=log, flush=True)
            if line.startswith("GAP "):
                if (out / "first-gap.txt").exists():
                    raise RuntimeError("Duplicate gap from relay")
                marker = base64.b64decode(line[4:], validate=True)
                if not marker.strip():
                    raise RuntimeError("Empty probe marker")
                publish(out / "first-gap.txt", marker)
                kd_code = watcher.wait()
                relay.stdin.write("RELEASE\n" if kd_code == 0 else "INCOMPLETE\n")
                relay.stdin.flush()
                deadline = time.monotonic() + timeout
                if kd_code:
                    (out / "kd-error.txt").write_text(str(kd_code))
            elif line.startswith("END "):
                return int(line[4:])
    raise TimeoutError("Relay observation expired")


def live(out):
    out.mkdir(parents=True)
    run = uuid.uuid4().hex
    remote = f"C:/elish/pkg/r13-{run}"
    scpdir = f"{PEER}:/elish/pkg/r13-{run}"
    ssh = [GIT / "ssh.exe", *OPTIONS, PEER]
    scp = [GIT / "scp.exe", *OPTIONS]
    probe = HERE / "probe/frame-series-arm64.exe"
    digest = hashlib.sha256(probe.read_bytes()).hexdigest()
    (out / "session.json").write_text(json.dumps(dict(run=run, remote=remote, probe_sha256=digest)))
    subprocess.run([*ssh, "powershell -NoProfile -Command", f'"New-Item -ItemType Directory -ErrorAction Stop -Path {remote} | Out-Null"'], check=True)
    subprocess.run([*scp, HERE / "relay.ps1", HERE / "capture.ps1", probe, scpdir + "/"], check=True)
    ready, done = out / "ready.txt", out / "done.txt"
    watcher = subprocess.Popen([sys.executable, HERE / "watch_kd.py", "--live", "--out", out / "kd",
                                "--marker", out / "first-gap.txt", "--ready", ready, "--done", done,
                                "--logger", f"ElishFrame13-{run}"])
    started = False
    try:
        deadline = time.monotonic() + 1500
        while not ready.exists():
            if watcher.poll() is not None or time.monotonic() > deadline:
                raise RuntimeError("KD baseline unavailable")
            time.sleep(0.1)
        cmd = f"powershell -NoProfile -ExecutionPolicy Bypass -File {remote}/relay.ps1 -Run {run} -ProbeSHA256 {digest}"
        with subprocess.Popen([*ssh, cmd], text=True, stdin=subprocess.PIPE,
                              stdout=subprocess.PIPE) as relay:
            started = True
            try:
                code = observe(relay, watcher, out)
                if relay.wait(timeout=15):
                    raise RuntimeError("SSH relay failed")
            finally:
                if relay.poll() is None:
                    relay.terminate()
    finally:
        publish(done, b"done\n")
        # Allow debugger cleanup even when the remote session disappears.
        try:
            kd_code = watcher.wait()
        finally:
            if started:
                subprocess.run([*scp, "-r", scpdir + "/result", out], check=True, timeout=180)
    if kd_code or (out / "kd-error.txt").exists():
        raise RuntimeError("KD capture incomplete; inspect observer output")
    return code


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--live", action="store_true", required=True)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    sys.exit(live(args.out.resolve()))
