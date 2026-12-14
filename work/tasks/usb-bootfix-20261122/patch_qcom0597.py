#!/usr/bin/env python3
"""Patch ControlSet001\\Enum\\ACPI\\QCOM0597\\0\\ConfigFlags 0 -> 1 in a copy of SYSTEM."""

import hashlib
import os
import shutil
import struct
import hivex

TASK_DIR = "/mnt/c/elish-pc/work/tasks/usb-bootfix-20261122"
SRC_HIVE = os.path.join(TASK_DIR, "backup", "SYSTEM")
DST_HIVE = os.path.join(TASK_DIR, "SYSTEM.patched")


def sha1_file(path: str) -> str:
    h = hashlib.sha1()
    with open(path, "rb") as f:
        while True:
            chunk = f.read(1024 * 1024)
            if not chunk:
                break
            h.update(chunk)
    return h.hexdigest().upper()


def get_node(h: hivex.Hivex, base: int, path: str) -> int:
    node = base
    for part in path.split("\\"):
        if not part:
            continue
        node = h.node_get_child(node, part)
        if node is None:
            raise RuntimeError(f"Missing registry node: {path} (failed at {part})")
    return node


def get_dword(h: hivex.Hivex, node: int, name: str) -> int:
    val = h.node_get_value(node, name)
    if val is None:
        raise RuntimeError(f"Missing value: {name}")
    t, data = h.value_value(val)
    if t != 4 or len(data) != 4:
        raise RuntimeError(f"Value {name} is not REG_DWORD (t={t}, len={len(data)})")
    return struct.unpack("<I", data)[0]


def main() -> None:
    if not os.path.isfile(SRC_HIVE):
        raise RuntimeError(f"Source hive not found: {SRC_HIVE}")

    src_sha1 = sha1_file(SRC_HIVE)
    expected_src = "AAB3F2703EBFB9E714F5544BFD03E0964BDE8419"
    if src_sha1 != expected_src:
        raise RuntimeError(f"Unexpected backup SYSTEM SHA1: {src_sha1} != {expected_src}")

    shutil.copy2(SRC_HIVE, DST_HIVE)

    h = hivex.Hivex(DST_HIVE, write=True)
    root = h.root()
    sel = get_node(h, root, "Select")
    cur = get_dword(h, sel, "Current")
    if cur != 1:
        raise RuntimeError(f"Expected Select\\Current == 1, got {cur}")

    qcom0597 = get_node(h, root, "ControlSet001\\Enum\\ACPI\\QCOM0597\\0")
    old_cf = get_dword(h, qcom0597, "ConfigFlags")
    if old_cf != 0:
        raise RuntimeError(f"Expected ConfigFlags == 0 before patch, got {old_cf}")

    h.node_set_value(
        qcom0597,
        {
            "key": "ConfigFlags",
            "t": 4,
            "value": struct.pack("<I", 1),
        },
    )
    h.commit(None)
    del h

    # Read-only verification pass
    hr = hivex.Hivex(DST_HIVE, write=False)
    rroot = hr.root()
    checks = [
        ("ControlSet001\\Enum\\ACPI\\QCOM0597\\0", "ConfigFlags", 1),
        ("ControlSet001\\Services\\elishusb", "Start", 4),
        ("ControlSet001\\Services\\QCDX", "Start", 3),
        ("ControlSet001\\Services\\elishbat", "Guard", 0),
        ("ControlSet001\\Services\\sshd", "Start", 2),
        ("ControlSet001\\Control\\CrashControl", "AutoReboot", 0),
        ("ControlSet001\\Control\\CrashControl", "DisplayParameters", 1),
    ]
    for sub, val_name, expected in checks:
        node = get_node(hr, rroot, sub)
        actual = get_dword(hr, node, val_name)
        if actual != expected:
            raise RuntimeError(f"Verification mismatch at {sub}\\{val_name}: {actual} != {expected}")
        print(f"VERIFIED {sub}\\{val_name} = {actual}")

    dst_sha1 = sha1_file(DST_HIVE)
    print(f"SRC_SIZE={os.path.getsize(SRC_HIVE)} SRC_SHA1={src_sha1}")
    print(f"DST_SIZE={os.path.getsize(DST_HIVE)} DST_SHA1={dst_sha1}")
    print("PATCH_OK")


if __name__ == "__main__":
    main()
