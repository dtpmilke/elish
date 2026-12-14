"""Stage the approved UEFI payload in boot_b and verify an exact rollback."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import shlex
import struct
import subprocess
import tempfile
import uuid
import zlib

ROOT = Path(__file__).resolve().parents[3]
BACKUP = ROOT / "backup/android/boot_b-before-bdfsid-20261204.img"
IMAGE = ROOT / "data/xe/elish-gpu/next/img/Mu-elish-dcvs1-pep12c-soid3-bdfsid.img"
SERIAL = "ELISH_SERIAL"
BOOT_B = "/dev/block/by-name/boot_b"
DISK = "/dev/block/sde"
PARTITION = "/dev/block/sde37"
SECTOR = 4096
SIZE = 201326592
OLD_HASH = "c3f3d84ce5f9f6716a2f2503ca5160bd10b8b33d7d1eed5d1c675dd613da4ac9"
IMAGE_HASH = "b635aaca79b5c25d79bf10758851a70a8eb2db7f74bc019fd1e0731e71d3fec2"

def sha256(data):
    return hashlib.sha256(data).hexdigest()

def digest_file(path):
    with path.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()

def plan():
    image = IMAGE.read_bytes()
    if sha256(image) != IMAGE_HASH or len(image) != 2000896:
        raise ValueError("Unexpected bdfsid image")
    if BACKUP.stat().st_size != SIZE or digest_file(BACKUP) != OLD_HASH:
        raise ValueError("Backup does not match the original slot")
    span = (len(image) + SECTOR - 1) // SECTOR * SECTOR
    with BACKUP.open("rb") as f:
        original = f.read(span)
        staged = image + original[len(image):]
        if original[:8] != b"ANDROID!" or image[:8] != b"ANDROID!":
            raise ValueError("Expected Android boot images in both inputs")
        if original[36:44] != image[36:44]:
            raise ValueError("Boot image page size or header version differs")
        if staged[len(image):] != original[len(image):] or len(staged) % SECTOR:
            raise ValueError("Staging envelope would change bytes outside the image")
        old_full = hashlib.sha256(original)
        new_full = hashlib.sha256(staged)
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            old_full.update(chunk)
            new_full.update(chunk)
    if old_full.hexdigest() != OLD_HASH:
        raise ValueError("Offline restore does not reproduce the complete backup")
    return original, staged, new_full.hexdigest()

def adb(*args, raw=False, timeout=45):
    command = [os.environ["ELISH_TOWIN_ADB"], "-s", SERIAL, *args]
    result = subprocess.run(command, capture_output=True, timeout=timeout)
    if result.returncode:
        details = (result.stdout + result.stderr).decode("utf-8", "replace").strip()
        raise RuntimeError(f"ADB exit {result.returncode}: {details}")
    return result.stdout if raw else result.stdout.decode("utf-8", "strict").strip()

def su(command, raw=False, timeout=45):
    mode = ["exec-out"] if raw else ["shell", "-T"]
    return adb(*mode, "su -c " + shlex.quote(command), raw=raw, timeout=timeout)

def device_gate():
    props = adb("shell", "getprop ro.product.device; getprop ro.serialno; getprop sys.boot_completed; getprop ro.boot.slot_suffix").splitlines()
    if props != ["elish", SERIAL, "1", "_a"]:
        raise ValueError(f"Android slot A / expected device required: {props}")
    checks = su(
        "set -e; /system/bin/id -u; /system/bin/toybox readlink -f " + BOOT_B +
        "; /system/bin/toybox blockdev --getsize64 " + BOOT_B +
        "; cat /sys/class/block/sde/queue/logical_block_size /sys/class/block/sde37/start /sys/class/block/sde37/size /sys/class/block/sde37/partition"
        "; /data/adb/magisk/bootctl get-current-slot; /data/adb/magisk/bootctl is-slot-marked-successful 0"
        "; /data/adb/magisk/bootctl get-snapshot-merge-status"
    ).splitlines()
    if checks != ["0", PARTITION, str(SIZE), str(SECTOR), "3149232", "393216", "37", "0", "1", "MergeStatus::NONE"]:
        raise ValueError(f"Partition identity, Android success or OTA state differs: {checks}")

def gpt_snapshot():
    disk_prefix = su(f"/system/bin/toybox head -c 65536 {DISK}", raw=True)
    if len(disk_prefix) != 65536:
        raise ValueError("GPT read did not return exactly 64 KiB")
    header = disk_prefix[SECTOR:2 * SECTOR]
    sig, revision, header_size, header_crc = struct.unpack_from("<8sIII", header)
    if sig != b"EFI PART" or revision != 0x10000 or not 92 <= header_size <= SECTOR:
        raise ValueError("Unexpected GPT header")
    header_check = bytearray(header[:header_size])
    struct.pack_into("<I", header_check, 16, 0)
    if zlib.crc32(header_check) != header_crc:
        raise ValueError("GPT header CRC mismatch")
    table_lba, entries, entry_size, table_crc = struct.unpack_from("<QIII", header, 72)
    table_start = table_lba * SECTOR
    table_size = entries * entry_size
    if table_lba < 2 or not 37 <= entries <= 128 or not 128 <= entry_size <= 512 or table_start + table_size > len(disk_prefix):
        raise ValueError("Invalid GPT table geometry")
    table = disk_prefix[table_start:table_start + table_size]
    if zlib.crc32(table) != table_crc:
        raise ValueError("GPT entry-array CRC mismatch")
    slots = {}
    for idx in range(entries):
        entry = table[idx * entry_size:(idx + 1) * entry_size]
        name = entry[56:128].decode("utf-16-le").rstrip("\0")
        if name in ("boot_a", "boot_b"):
            start, end, attrs = struct.unpack_from("<QQQ", entry, 32)
            slots[name] = (idx + 1, start, end, attrs)
    if set(slots) != {"boot_a", "boot_b"}:
        raise ValueError("Could not identify both boot partitions")
    idx, start, end, _ = slots["boot_b"]
    if (idx, start, end - start + 1) != (37, 3149232 // 8, SIZE // SECTOR):
        raise ValueError("GPT boot_b does not match the verified device node")
    if not slots["boot_a"][3] & (1 << 50) or slots["boot_b"][3] & (1 << 50):
        raise ValueError("Expected A selected and B inactive")
    return {
        "entry_array_sha256": sha256(table),
        "boot_a_attributes": f"{slots['boot_a'][3]:016x}",
        "boot_b_attributes": f"{slots['boot_b'][3]:016x}",
    }

def remote_hash(path):
    fields = su(f"/system/bin/toybox sha256sum {shlex.quote(path)}").split()
    if len(fields) != 2 or fields[1] != path or not re.fullmatch("[0-9a-f]{64}", fields[0]):
        raise ValueError(f"Unexpected digest output for {path}")
    return fields[0]

def write_prefix(source, expected_prefix, expected_full, snapshot, block_count):
    device_gate()
    if gpt_snapshot() != snapshot:
        raise ValueError("GPT attributes or entries changed")
    guard = (
        f'[ "$(/system/bin/toybox readlink -f {BOOT_B})" = {PARTITION} ] && '
        f'[ "$(/system/bin/toybox blockdev --getsize64 {BOOT_B})" = {SIZE} ] && '
        f'[ "$(/system/bin/toybox stat -c %s {source})" = {block_count * SECTOR} ] && '
        f'[ "$(/system/bin/toybox sha256sum {source} | /system/bin/toybox cut -d\' \' -f1)" = {expected_prefix} ] && '
        f'/system/bin/toybox dd if={source} of={BOOT_B} bs={SECTOR} count={block_count} conv=notrunc,fsync'
    )
    su(guard)
    actual = remote_hash(BOOT_B)
    if actual != expected_full:
        raise ValueError(f"Unexpected full slot digest after writing: {actual}")
    if gpt_snapshot() != snapshot:
        raise ValueError("GPT metadata changed after writing the boot partition")
    return actual

def run(mode, old, new, staged_hash):
    device_gate()
    snapshot = gpt_snapshot()
    print("GPT_BEFORE=" + json.dumps(snapshot), flush=True)
    actual = remote_hash(BOOT_B)
    if mode == "stage" and actual != OLD_HASH:
        raise ValueError("Slot B is not the backed-up original")
    if mode == "restore" and actual != staged_hash:
        raise ValueError("Only the exactly staged image can be restored by this command")
    remote = "/data/local/tmp/elish-bdfsid-" + uuid.uuid4().hex
    old_remote, new_remote = remote + "/original.bin", remote + "/staged.bin"
    block_count = len(old) // SECTOR
    adb("shell", "mkdir -m 700 " + remote)
    preserve_remote = False
    try:
        with tempfile.TemporaryDirectory(prefix="elish-slot-b-") as scratch:
            for name, payload, target in (
                ("original.bin", old, old_remote), ("staged.bin", new, new_remote),
            ):
                path = Path(scratch) / name
                path.write_bytes(payload)
                adb("push", str(path), target)
                if remote_hash(target) != sha256(payload):
                    raise ValueError(f"{name} transfer did not verify")

        if mode == "restore":
            verified = write_prefix(old_remote, sha256(old), OLD_HASH, snapshot, block_count)
            print(f"ORIGINAL_RESTORED_SHA256={verified}", flush=True)
        else:
            try:
                tested = write_prefix(new_remote, sha256(new), staged_hash, snapshot, block_count)
                print(f"TRIAL_BDFSID_SHA256={tested}", flush=True)
                checked = write_prefix(old_remote, sha256(old), OLD_HASH, snapshot, block_count)
                print(f"LIVE_ROLLBACK_VERIFIED_SHA256={checked}", flush=True)
                final = write_prefix(new_remote, sha256(new), staged_hash, snapshot, block_count)
                print(f"FINAL_BDFSID_SHA256={final}", flush=True)
            except Exception:
                preserve_remote = True
                try:
                    restored = write_prefix(old_remote, sha256(old), OLD_HASH, snapshot, block_count)
                    print(f"FAILURE_ROLLBACK_SHA256={restored}", flush=True)
                except Exception as rollback_error:
                    print(f"ROLLBACK_UNCONFIRMED; HOST_BACKUP={BACKUP}; STAGED_BACKUP={old_remote}; {rollback_error}", flush=True)
                raise
        print("GPT_AFTER=" + json.dumps(gpt_snapshot()), flush=True)
    finally:
        if not preserve_remote:
            adb("shell", f"rm -f {old_remote} {new_remote}; rmdir {remote}")

if __name__ == "__main__":
    parser = argparse.ArgumentParser(__doc__)
    parser.add_argument("mode", choices=("check", "inspect", "stage", "restore"))
    args = parser.parse_args()
    old, new, planned = plan()
    print(f"ORIGINAL_BACKUP_SHA256={OLD_HASH}")
    print(f"STAGED_FULL_SHA256={planned}")
    print(f"WRITE_ENVELOPE_BYTES={len(new)}")
    print("OFFLINE_ROLLBACK_MATCHES_FULL_BACKUP")
    if args.mode == "inspect":
        device_gate()
        print("GPT=" + json.dumps(gpt_snapshot()))
        print("CURRENT_SLOT_B_SHA256=" + remote_hash(BOOT_B))
    elif args.mode in ("stage", "restore"):
        run(args.mode, old, new, planned)
