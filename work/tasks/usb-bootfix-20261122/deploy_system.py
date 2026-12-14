#!/usr/bin/env python3
"""Deploy SYSTEM.patched to tablet sda36 with backup, read-back SHA1, and cleanup."""

import hashlib
import os
import subprocess
import sys

ADB = r"C:\Users\localuser\AppData\Local\Microsoft\WinGet\Packages\Google.PlatformTools_Microsoft.Winget.Source_8wekyb3d8bbwe\platform-tools\adb.exe"
SERIAL = "ELISH_SERIAL"
TASK_DIR = r"C:\elish-pc\work\tasks\usb-bootfix-20261122"
PATCHED_HIVE = os.path.join(TASK_DIR, "SYSTEM.patched")
APPLY_SH = os.path.join(TASK_DIR, "apply_qcom0597.sh")
APPLY_SH_LF = os.path.join(TASK_DIR, "apply_qcom0597.lf.sh")
EXPECTED_NEW = "b64080fa3462fa26a7d2d8653b9c96fa2634f59f"


def sha1_file(path: str) -> str:
    h = hashlib.sha1()
    with open(path, "rb") as f:
        while True:
            chunk = f.read(1024 * 1024)
            if not chunk:
                break
            h.update(chunk)
    return h.hexdigest().lower()


def run(cmd: list[str], check: bool = True) -> subprocess.CompletedProcess:
    res = subprocess.run(cmd, capture_output=True, text=True)
    if res.stdout:
        print(res.stdout, end="" if res.stdout.endswith("\n") else "\n")
    if res.stderr:
        print("STDERR:", res.stderr, end="" if res.stderr.endswith("\n") else "\n", file=sys.stderr)
    if check and res.returncode != 0:
        raise RuntimeError(f"Command failed (rc={res.returncode}): {' '.join(cmd)}")
    return res


def main() -> None:
    if not os.path.isfile(PATCHED_HIVE):
        raise RuntimeError(f"Missing {PATCHED_HIVE}")
    local_sha = sha1_file(PATCHED_HIVE)
    if local_sha != EXPECTED_NEW:
        raise RuntimeError(f"Local SYSTEM.patched SHA1 mismatch: {local_sha} != {EXPECTED_NEW}")
    print(f"Local SYSTEM.patched SHA1 verified: {local_sha}")

    # Normalize shell script to LF
    raw_sh = open(APPLY_SH, "rb").read().replace(b"\r\n", b"\n")
    with open(APPLY_SH_LF, "wb") as f:
        f.write(raw_sh)
    sh_sha = sha1_file(APPLY_SH_LF)

    # Confirm device state
    st = run([ADB, "-s", SERIAL, "get-state"]).stdout.strip()
    if st != "device":
        raise RuntimeError(f"Tablet {SERIAL} not in device state: {st}")

    # Push files
    print("Pushing SYSTEM.patched and apply_qcom0597.sh...")
    run([ADB, "-s", SERIAL, "push", PATCHED_HIVE, "/data/local/tmp/SYSTEM.patched"])
    run([ADB, "-s", SERIAL, "push", APPLY_SH_LF, "/data/local/tmp/apply_qcom0597.sh"])

    # Verify remote hashes and shell syntax before su execution
    r_sh = run([ADB, "-s", SERIAL, "shell", "sha1sum /data/local/tmp/apply_qcom0597.sh"]).stdout.strip().split()[0]
    if r_sh != sh_sha:
        raise RuntimeError(f"Remote shell hash mismatch: {r_sh} != {sh_sha}")
    run([ADB, "-s", SERIAL, "shell", "sh -n /data/local/tmp/apply_qcom0597.sh"])

    # Execute as root
    try:
        res = run([ADB, "-s", SERIAL, "shell", "/debug_ramdisk/su -c 'sh /data/local/tmp/apply_qcom0597.sh'"])
        if "DEPLOY_SYSTEM_OK" not in res.stdout:
            raise RuntimeError("DEPLOY_SYSTEM_OK marker missing in output!")
    finally:
        run([ADB, "-s", SERIAL, "shell", "rm -f /data/local/tmp/apply_qcom0597.sh"], check=False)


if __name__ == "__main__":
    main()
