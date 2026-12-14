#!/usr/bin/env python3
"""Deploy sshd_config.fixed in-place on sda36 with backup, read-back SHA1, and cleanup."""

import hashlib
import os
import subprocess
import sys

ADB = r"C:\Users\localuser\AppData\Local\Microsoft\WinGet\Packages\Google.PlatformTools_Microsoft.Winget.Source_8wekyb3d8bbwe\platform-tools\adb.exe"
SERIAL = "ELISH_SERIAL"
TASK_DIR = r"C:\elish-pc\work\tasks\usb-bootfix-20261122"
ORIG_CFG = os.path.join(TASK_DIR, "backup", "sshd_config.orig")
FIXED_CFG = os.path.join(TASK_DIR, "sshd_config.fixed")
APPLY_SH = os.path.join(TASK_DIR, "apply_sshd_config.sh")
APPLY_SH_LF = os.path.join(TASK_DIR, "apply_sshd_config.lf.sh")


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
    if not os.path.isfile(ORIG_CFG) or not os.path.isfile(FIXED_CFG):
        raise RuntimeError("Missing orig or fixed sshd_config")

    old_sha = sha1_file(ORIG_CFG)
    new_sha = sha1_file(FIXED_CFG)
    if old_sha == new_sha:
        raise RuntimeError("ORIG and FIXED hashes are identical!")
    print(f"OLD_SHA1={old_sha}")
    print(f"NEW_SHA1={new_sha}")

    # Normalize shell script to LF
    raw_sh = open(APPLY_SH, "rb").read().replace(b"\r\n", b"\n")
    with open(APPLY_SH_LF, "wb") as f:
        f.write(raw_sh)
    sh_sha = sha1_file(APPLY_SH_LF)

    st = run([ADB, "-s", SERIAL, "get-state"]).stdout.strip()
    if st != "device":
        raise RuntimeError(f"Tablet {SERIAL} not in device state: {st}")

    print("Pushing sshd_config.fixed and apply_sshd_config.sh...")
    run([ADB, "-s", SERIAL, "push", FIXED_CFG, "/data/local/tmp/sshd_config.fixed"])
    run([ADB, "-s", SERIAL, "push", APPLY_SH_LF, "/data/local/tmp/apply_sshd_config.sh"])

    r_sh = run([ADB, "-s", SERIAL, "shell", "sha1sum /data/local/tmp/apply_sshd_config.sh"]).stdout.strip().split()[0]
    if r_sh != sh_sha:
        raise RuntimeError(f"Remote shell hash mismatch: {r_sh} != {sh_sha}")
    run([ADB, "-s", SERIAL, "shell", "sh -n /data/local/tmp/apply_sshd_config.sh"])

    try:
        res = run([
            ADB, "-s", SERIAL, "shell",
            f"/debug_ramdisk/su -c 'sh /data/local/tmp/apply_sshd_config.sh {old_sha} {new_sha}'"
        ])
        if "DEPLOY_SSHD_OK" not in res.stdout:
            raise RuntimeError("DEPLOY_SSHD_OK marker missing in output!")
    finally:
        run([ADB, "-s", SERIAL, "shell", "rm -f /data/local/tmp/apply_sshd_config.sh"], check=False)


if __name__ == "__main__":
    main()
