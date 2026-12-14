#!/usr/bin/env python3
"""Deploy SYSTEM.step3b to tablet sda36 with backup and read-back SHA1 verification."""

import hashlib
import os
import subprocess
import sys

ADB = r"C:\Users\localuser\AppData\Local\Microsoft\WinGet\Packages\Google.PlatformTools_Microsoft.Winget.Source_8wekyb3d8bbwe\platform-tools\adb.exe"
SERIAL = "ELISH_SERIAL"
TASK_DIR = r"C:\elish-pc\work\tasks\usb-bootfix-20261122"
SRC_HIVE = os.path.join(TASK_DIR, "backup_step3b", "SYSTEM")
DST_HIVE = os.path.join(TASK_DIR, "SYSTEM.step3b")
APPLY_SH = os.path.join(TASK_DIR, "apply_step3b.sh")
APPLY_SH_LF = os.path.join(TASK_DIR, "apply_step3b.lf.sh")


def sha1_file(path: str) -> str:
    h = hashlib.sha1()
    with open(path, "rb") as f:
        while True:
            c = f.read(1024 * 1024)
            if not c:
                break
            h.update(c)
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
    old_sha = sha1_file(SRC_HIVE)
    new_sha = sha1_file(DST_HIVE)
    print(f"OLD={old_sha} NEW={new_sha}")
    if old_sha == new_sha:
        raise RuntimeError("OLD and NEW SHA1 are identical")

    raw_sh = open(APPLY_SH, "rb").read().replace(b"\r\n", b"\n")
    with open(APPLY_SH_LF, "wb") as f:
        f.write(raw_sh)

    run([ADB, "-s", SERIAL, "push", DST_HIVE, "/data/local/tmp/SYSTEM.step3b"])
    run([ADB, "-s", SERIAL, "push", APPLY_SH_LF, "/data/local/tmp/apply_step3b.sh"])
    run([ADB, "-s", SERIAL, "shell", "sh -n /data/local/tmp/apply_step3b.sh"])
    try:
        res = run([
            ADB, "-s", SERIAL, "shell",
            f"/debug_ramdisk/su -c 'sh /data/local/tmp/apply_step3b.sh {old_sha} {new_sha}'"
        ])
        if "DEPLOY_STEP3B_OK" not in res.stdout:
            raise RuntimeError("Missing DEPLOY_STEP3B_OK")
    finally:
        run([ADB, "-s", SERIAL, "shell", "rm -f /data/local/tmp/apply_step3b.sh"], check=False)


if __name__ == "__main__":
    main()
