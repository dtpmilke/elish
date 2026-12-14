"""Offline consistency check for the captured elish GPU0 snapshot only."""
from pathlib import Path
from hashlib import sha256
import re
import struct

tasks = Path(__file__).resolve().parents[1]
capture = tasks / "clean-install-20261206/gpu-ssh"
driver = tasks / "gpu-wddm-from-scratch-20261206"
render = driver / "render-only-arm64"
hashes = {}


def read(path):
    raw = path.read_bytes()
    hashes[str(path.relative_to(tasks.parent))] = sha256(raw).hexdigest()
    return raw.decode("utf-8-sig", errors="replace")


def decode(data):
    result = []
    i = 0
    while data[i:] != b"\x79\x00":
        tag, size = struct.unpack_from("<BH", data, i)
        if (tag, size) == (0x86, 9):
            base, length = struct.unpack_from("<II", data, i + 4)
            result.append(("mem", base, base + length - 1))
        elif (tag, size) == (0x89, 6) and data[i + 4] == 1:
            result.append(("irq", struct.unpack_from("<I", data, i + 5)[0]))
        else:
            raise ValueError("Unexpected descriptor at byte %d" % i)
        i += 3 + size
    return result


def verify(entries, pnp):
    memory = [(int(a, 16), int(b, 16)) for a, b in
              re.findall(r"0x(\w+) - 0x(\w+)", pnp)]
    irq = [int(x, 16) for x in re.findall(r"0x(\w+) \(\d+\)", pnp)]
    if memory != [e[1:] for e in entries if e[0] == "mem"]:
        raise ValueError("Memory mismatch")
    if irq != [e[1] for e in entries if e[0] == "irq"]:
        raise ValueError("IRQ mismatch")


dsdt = read(capture / "live-dsdt.dsl").split("Device (GPU0)", 1)[1]
deps = re.findall(r"\\_SB\.(\w+)", dsdt.split("Name (_DEP,", 1)[1].split("})", 1)[0])
ssdt = read(capture / "live-SSD3.dsl").split(r"Scope (\_SB.GPU0)", 1)[1]
crs, resi = ssdt.split("Method (RESI", 1)
data = bytes(int(x, 16) for line in crs.splitlines() if "/*" in line
             for x in re.findall(r"0x([0-9A-F]{2})", line.split("//")[0]))
entries = decode(data)
names = re.findall(r'"RESOURCE",\s*"(\w+)"', resi.split("})", 1)[0])
if len(deps) != 10 or len(entries) != 14 or len(names) != len(entries):
    raise ValueError("Unexpected capture layout")
pnp = read(capture / "gpu0-live-resources.txt").split("LOGCONF:")[0]
verify(entries, pnp)
print("GPU0 _DEP", *deps)
for name, entry in zip(names, entries):
    print("%-20s" % name, entry[0], *(hex(v) for v in entry[1:]))
print("PASS _CRS vs PnP (order within each type, not translated vectors)")
try:
    verify(entries, pnp.replace("0x0000014C", "0x0000014D"))
except ValueError as exc:
    if str(exc) != "IRQ mismatch":
        raise
    print("PASS rejected altered GFX IRQ")
else:
    raise ValueError("Negative control failed")
log = read(render / "qcpep-icb-ab/pgcm-gpu-after-rollback.log")
print(*[line for line in log.splitlines() if "DEV_253A" in line or line.startswith("BOOT=")], sep="\n")
inf = read(render / "package/ElishA650Render.inf")
print("Model", re.findall(r"(?m)^%DeviceDesc%=Install,(\S+)", inf))
for filename in ("wddm_render.c", "a650_resource.c", "a650_render_platform.c",
                 "a650_windows_io.c", "a650_engine.c", "a650_smmu.c"):
    source = read(driver / "src" / filename)
    if filename == "a650_resource.c":
        print("Port unused:", "UNREFERENCED_PARAMETER(port)" in source,
              "ends unsupported:", source.rstrip().endswith("return STATUS_NOT_SUPPORTED;\n}"))
    if filename == "wddm_render.c":
        print("QueryAdapterInfo mentioned:", "DxgkDdiQueryAdapterInfo" in source)
for filename in ("sm8250.dtsi", "a6xx_gmu.c", "a6xx_hfi.c"):
    read(tasks.parent / "scout/refs-a650-20261109/kernel" / filename)
for path, digest in hashes.items():
    print(digest, path)
