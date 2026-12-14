#!/usr/bin/env python3
"""Patch FriendlyName='Qualcomm(R) Adreno(TM) 650 GPU' and BootExecute autochk /p on SYSTEM copy."""

import hashlib
import os
import shutil
import struct
import hivex

TASK_DIR = "/mnt/c/elish-pc/work/tasks/usb-bootfix-20261122"
SRC_HIVE = os.path.join(TASK_DIR, "backup_step3b", "SYSTEM")
DST_HIVE = os.path.join(TASK_DIR, "SYSTEM.step3b")
TARGET_NAME = "Qualcomm(R) Adreno(TM) 650 GPU"


def sha1_file(path: str) -> str:
    h = hashlib.sha1()
    with open(path, "rb") as f:
        while True:
            chunk = f.read(1024 * 1024)
            if not chunk:
                break
            h.update(chunk)
    return h.hexdigest().lower()


def get_node(h: hivex.Hivex, base: int, path: str) -> int:
    node = base
    for part in path.split("\\"):
        if not part:
            continue
        node = h.node_get_child(node, part)
        if node is None:
            raise RuntimeError(f"Missing node: {path} (at {part})")
    return node


def get_dword(h: hivex.Hivex, node: int, name: str) -> int:
    v = h.node_get_value(node, name)
    if v is None:
        raise RuntimeError(f"Missing DWORD {name}")
    t, d = h.value_value(v)
    if t != 4 or len(d) != 4:
        raise RuntimeError(f"{name} not DWORD (t={t}, len={len(d)})")
    return struct.unpack("<I", d)[0]


def get_sz(h: hivex.Hivex, node: int, name: str) -> str:
    v = h.node_get_value(node, name)
    if v is None:
        return ""
    t, d = h.value_value(v)
    return d.decode("utf-16le", "replace").rstrip("\x00")


def encode_sz(s: str) -> bytes:
    return (s + "\x00").encode("utf-16le")


def encode_multi_sz(items: list[str]) -> bytes:
    return ("\x00".join(items) + "\x00\x00").encode("utf-16le")


def main() -> None:
    src_sha = sha1_file(SRC_HIVE)
    expected_src = "bd82ae78cea18815a864bd1e001151e15a2cbdd0"
    if src_sha != expected_src:
        raise RuntimeError(f"Unexpected SRC SHA1: {src_sha} != {expected_src}")

    shutil.copy2(SRC_HIVE, DST_HIVE)
    h = hivex.Hivex(DST_HIVE, write=True)
    root = h.root()

    # Verify Step 3a persisted
    assert get_dword(h, get_node(h, root, "ControlSet001\\Enum\\ACPI\\QCOM0597\\0"), "ConfigFlags") == 1
    assert get_dword(h, get_node(h, root, "ControlSet001\\Services\\sshd"), "DelayedAutostart") == 0
    assert get_dword(h, get_node(h, root, "ControlSet001\\Services\\QCDX"), "Start") == 3
    cls3 = get_node(h, root, "ControlSet001\\Control\\Class\\{4d36e968-e325-11ce-bfc1-08002be10318}\\0003")
    print("Existing Class\\0003 DriverDesc:", get_sz(h, cls3, "DriverDesc"))

    # 1. Set FriendlyName on GPU Enum node
    gpu_enum = get_node(h, root, "ControlSet001\\Enum\\ACPI\\VEN_QCOM&DEV_253A&SUBSYS_MTP08250&REV_0D1E\\0")
    h.node_set_value(gpu_enum, {"key": "FriendlyName", "t": 1, "value": encode_sz(TARGET_NAME)})

    # 2. Set BootExecute to run forced autochk /p on C: once
    sm = get_node(h, root, "ControlSet001\\Control\\Session Manager")
    old_be_val = h.node_get_value(sm, "BootExecute")
    if old_be_val:
        t, d = h.value_value(old_be_val)
        print("Old BootExecute:", [x for x in d.decode("utf-16le", "replace").split("\x00") if x])
    new_be = ["autocheck autochk /p \\??\\C:", "autocheck autochk *"]
    h.node_set_value(sm, {"key": "BootExecute", "t": 7, "value": encode_multi_sz(new_be)})

    h.commit(None)
    del h

    # Read-back verification
    hr = hivex.Hivex(DST_HIVE, write=False)
    rroot = hr.root()
    fn = get_sz(hr, get_node(hr, rroot, "ControlSet001\\Enum\\ACPI\\VEN_QCOM&DEV_253A&SUBSYS_MTP08250&REV_0D1E\\0"), "FriendlyName")
    if fn != TARGET_NAME:
        raise RuntimeError(f"FriendlyName mismatch: {fn!r}")
    be_v = hr.node_get_value(get_node(hr, rroot, "ControlSet001\\Control\\Session Manager"), "BootExecute")
    be_t, be_d = hr.value_value(be_v)
    be_list = [x for x in be_d.decode("utf-16le", "replace").split("\x00") if x]
    if be_t != 7 or be_list != new_be:
        raise RuntimeError(f"BootExecute mismatch: t={be_t} list={be_list}")

    dst_sha = sha1_file(DST_HIVE)
    print(f"VERIFIED FriendlyName = {fn}")
    print(f"VERIFIED BootExecute  = {be_list}")
    print(f"SRC_SHA1={src_sha}")
    print(f"DST_SHA1={dst_sha}")
    print("PATCH_STEP3B_OK")


if __name__ == "__main__":
    main()
