"""Offline, read-only verification of the exact UEFI image and Windows resource capture."""
import base64
import contextlib
import io
import json
import re
import runpy
from hashlib import sha256
from pathlib import Path
from struct import unpack_from


HERE = Path(__file__).resolve().parent
TASKS = HERE.parents[1]
HISTORIC = TASKS / "clean-install-20261206/gpu-ssh"
V06 = TASKS / "a650-v06"
V07 = HERE.parent
QCDX = TASKS / "qcdx-0d1e"


def digest(data):
    return sha256(data).hexdigest()


def package(data, offset):
    lead = data[offset]
    extra = lead >> 6
    start = offset + extra + 1
    count = lead if not extra else (lead & 0xF) | (int.from_bytes(data[offset + 1:start], "little") << 4)
    end = offset + count
    assert start <= end <= len(data)
    return data[start:end], end


def method(data, offset, name):
    assert data[offset] == 0x14
    body, end = package(data, offset + 1)
    assert body[:5] == name + b"\x00"
    return body[5:], end


def resource_buffer(data, offset):
    assert data[offset] == 0x11
    body, end = package(data, offset + 1)
    assert body[0] == 0x0A and body[1] == len(body) - 2
    return body[2:], end


def decode_resources(template):
    resources = []
    offset = 0
    while offset < len(template) - 2:
        tag, length = unpack_from("<BH", template, offset)
        item = template[offset + 3:offset + 3 + length]
        if tag == 0x86:
            flags, base, size = unpack_from("<BII", item)
            assert flags == 1 and length == 9 and size > 0
            resources.append({"type": "Memory", "base": base, "length": size})
        else:
            assert tag == 0x89 and length == 6
            flags, count, gsi = unpack_from("<BBI", item)
            assert count == 1 and flags == 1
            resources.append({"type": "Interrupt", "gsi": gsi, "flags": flags})
        offset += length + 3
    assert template[offset:] == b"\x79\x00"
    return resources


def decode_resi(method_body):
    assert method_body[:2] == b"\xA4\x12"
    outer, end = package(method_body, 2)
    assert end == len(method_body) and outer[:4] == b"\x10\x0A\x03\x00"
    offset = 4
    rows = []
    while offset < len(outer):
        assert outer[offset] == 0x12
        body, offset = package(outer, offset + 1)
        row = re.fullmatch(rb"\x03\x0DRESOURCE\x00\x0D([A-Z0-9_]+)\x00\x0D([A-Z]+)\x00", body)
        assert row
        rows.append({"role": row[1].decode(), "owner": row[2].decode()})
    assert len(rows) == outer[0] - 2
    return rows


def memory_ranges(text):
    return [(int(lo, 16), int(hi, 16)) for lo, hi in re.findall(r"(0x[0-9A-Fa-f]+)\s*-\s*(0x[0-9A-Fa-f]+)", text)]


extractor = runpy.run_path(str(TASKS / "nokd-20261115/verify_uefi_baseline.py"))
image = extractor["BASE"]
image_sha = digest(image.read_bytes())
launch_log = (V06 / "boot.log").read_text(encoding="utf-8-sig")
launcher = (TASKS / "auto-boot-gpu-20261210/boot-gpu-pep12c.ps1").read_text(encoding="utf-8-sig")
assert f"UEFI_SHA256_OK={image_sha.upper()}" in launch_log and "BOOT_SENT=ELISH_SERIAL" in launch_log
assert image.name in launcher and image_sha.upper() in launcher
with contextlib.redirect_stdout(io.StringIO()):
    modules = extractor["extract"](image)
raw_tables = [content for kind, content in extractor["sections"](modules[extractor["ACPI"]]) if kind == 0x19]
assert len(raw_tables) == 14
for table in raw_tables:
    assert len(table) == unpack_from("<I", table, 4)[0]
    if table[:4] in (b"DSDT", b"SSDT"):
        assert sum(table) % 256 == 0

overlay, = [table for table in raw_tables if table[:4] == b"SSDT" and table[16:24] == b"ELSHGPU\x00"]
dsdt, = [table for table in raw_tables if table[:4] == b"DSDT"]
assert overlay == (HISTORIC / "live-SSD3.aml").read_bytes()
old_dsdt = (HISTORIC / "live-dsdt.aml").read_bytes()
assert len(dsdt) == len(old_dsdt)
dsdt_differences = {hex(i): [a, b] for i, (a, b) in enumerate(zip(dsdt, old_dsdt)) if a != b}
assert dsdt_differences == {"0x9": [214, 20], "0x42": [0, 100], "0x43": [0, 1], "0x86": [0, 93]}
assert dsdt[0x3D:0x42] == b"SOID\x0C" and dsdt[0x81:0x86] == b"SDFE\x0B"

gpu_scope = b"\\._SB_GPU0"
scopes = []
for match in re.finditer(b"\x10", overlay):
    if gpu_scope in overlay[match.start() + 2:match.start() + 16]:
        scope, _ = package(overlay, match.start() + 1)
        if scope.startswith(gpu_scope):
            scopes.append(scope)
scope, = scopes
crs_body, after_crs = method(scope, len(gpu_scope), b"_CRS")
assert crs_body[0] == 0xA4
template, next_item = resource_buffer(crs_body, 1)
assert next_item == len(crs_body) and len(template) == 0x9E
resources = decode_resources(template)
resi, scope_end = method(scope, after_crs, b"RESI")
assert scope_end == len(scope)
roles = decode_resi(resi)
assert len(roles) == len(resources) == 14
resources = [dict(resource, index=i, **role) for i, (resource, role) in enumerate(zip(resources, roles))]
irq_roles = [(e["role"], e["gsi"]) for e in resources if e["type"] == "Interrupt"]
assert irq_roles == [("VSYNC_INTERRUPT", 0x73), ("GFX_INTERRUPT", 0x14C), ("VIDC_INTERRUPT", 0xCE), ("VIDC_WD_INTERRUPT", 0xCF)]
assert resources[5]["owner"] == "GRAPHICS"

gpu_body, _ = package(dsdt, 0x45A29)
assert gpu_body.startswith(b"GPU0") and dsdt[0x45A27:0x45A29] == b"\x5B\x82"
base_crs = re.search(rb"\x14[\x40-\x7F].XCRS\x00", gpu_body, re.S)
assert base_crs and b"XESI" in gpu_body
original_crs, _ = method(gpu_body, base_crs.start(), b"XCRS")
fallback = {}
for name in (b"ABUF", b"BBUF"):
    start = original_crs.index(b"\x08" + name) + 5
    original_template, _ = resource_buffer(original_crs, start)
    base_resources = decode_resources(original_template)
    assert len(base_resources) == 13
    fallback[name.decode()] = base_resources

raw = (V06 / "gpu-resources.raw").read_text(encoding="utf-8-sig")
pnp_capture = base64.b64decode(re.search(r"^PNP64=(.+)$", raw, re.M)[1], validate=True).decode("utf-8")
pnp_log = (V06 / "gpu-resources.log").read_text(encoding="utf-8-sig")
boot = re.search(r"^BOOT=(.+)$", raw, re.M)[1]
assert all(f"BOOT={boot}" in (QCDX / name).read_text(encoding="utf-8-sig") for name in ("probe.log", "switch.log", "verify.log", "events.log"))
windows_memory = [(r["base"], r["base"] + r["length"] - 1) for r in resources if r["type"] == "Memory"]
assert len(windows_memory) == 10 and memory_ranges(pnp_capture) == memory_ranges(pnp_log) == windows_memory
assert all(memory_ranges(pnp_log) != [(r["base"], r["base"] + r["length"] - 1) for r in rows if r["type"] == "Memory"] for rows in fallback.values())
assert "BasicDisplay" in pnp_capture and "REV_0D1E" in pnp_capture
assert not re.search(r"IRQ|Interrupt Resources|Ресурсы прерываний|^ALLOC", pnp_log, re.I | re.M)

v07 = (V07 / "src/a650_windows_io.c").read_text(encoding="utf-8-sig")
profile = v07.split("} ElishGpu0Profile[] = {", 1)[1].split("};", 1)[0]
defines = dict(re.findall(r"^#define (ELISH_[A-Z_]+) (?:UINT64_C\()?(0x[0-9a-f]+)", v07, re.M))
c_rows = re.findall(r"\{CmResourceType(Memory|Interrupt),\s*(\w+),\s*(\w+)\}", profile)
assert len(c_rows) == len(resources)
for (kind, start, length), r in zip(c_rows, resources):
    assert kind == r["type"]
    if kind == "Memory":
        assert (int(defines.get(start, start), 0), int(defines.get(length, length), 0)) == (r["base"], r["length"])

print(json.dumps({
    "image": image.name, "image_sha256": image_sha, "windows_boot": boot,
    "packed_acpi_table_count": len(raw_tables), "packed_dsdt_sha256": digest(dsdt),
    "historic_live_dsdt_sha256": digest(old_dsdt), "historic_dsdt_differences_offset_packed_historic": dsdt_differences,
    "packed_elshgpu_sha256": digest(overlay), "equals_historic_live_ssd3": True,
    "plain_win_pnp_windows_match_overlay": True, "pnp_capture_driver": "BasicDisplay",
    "pnp_report_irq_rows": 0, "actual_windows_cm_resource_list_captured": False,
    "v07_profile_matches_overlay_order_and_windows": True, "gpu0_crs_resi": resources,
    "dsdt_xcrs_buffers": fallback,
}, indent=2))
