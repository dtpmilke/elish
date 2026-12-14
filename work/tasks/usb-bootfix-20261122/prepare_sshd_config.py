#!/usr/bin/env python3
"""Comment out hardcoded ListenAddress 192.0.2.1 in sshd_config preserving line endings."""

import hashlib
import os
import sys

TASK_DIR = r"C:\elish-pc\work\tasks\usb-bootfix-20261122"
SRC = os.path.join(TASK_DIR, "backup", "sshd_config.orig")
DST = os.path.join(TASK_DIR, "sshd_config.fixed")


def sha1_bytes(b: bytes) -> str:
    return hashlib.sha1(b).hexdigest().lower()


def main() -> None:
    if not os.path.isfile(SRC):
        raise RuntimeError(f"Missing {SRC}")
    raw = open(SRC, "rb").read()
    old_sha = sha1_bytes(raw)

    target = b"ListenAddress 192.0.2.1"
    count = raw.count(target)
    if count != 1:
        raise RuntimeError(f"Expected exactly 1 occurrence of {target!r}, found {count}")
    if b"#ListenAddress 192.0.2.1" in raw:
        raise RuntimeError("ListenAddress 192.0.2.1 is already commented out!")

    fixed = raw.replace(target, b"#ListenAddress 192.0.2.1", 1)
    if len(fixed) != len(raw) + 1:
        raise RuntimeError("Unexpected length delta after replacement")

    with open(DST, "wb") as f:
        f.write(fixed)

    new_sha = sha1_bytes(fixed)
    print(f"ORIG len={len(raw)} sha1={old_sha}")
    print(f"FIXED len={len(fixed)} sha1={new_sha}")
    print("--- ORIG ---")
    print(raw.decode("utf-8", "replace"))
    print("--- FIXED ---")
    print(fixed.decode("utf-8", "replace"))
    print("PREPARE_SSHD_OK")


if __name__ == "__main__":
    main()
