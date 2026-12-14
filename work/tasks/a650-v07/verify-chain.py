"""Cross-check the captured boot, literal AML dependencies and proposed MMIO row. PC only."""
import contextlib
import io
import re
import runpy
from pathlib import Path

if not __debug__:
    raise RuntimeError("Run without -O")
here = Path(__file__).resolve().parent
root = here.parents[2]
with contextlib.redirect_stdout(io.StringIO()):
    v = runpy.run_path(str(here / "uefi-irq/verify.py"))
dsdt = v["dsdt"]
package = v["package"]
live = (here.parent / "a650-v06/live.log").read_text(encoding="utf-8-sig")
assert "BOOT=" + v["boot"] in live


def device(name):
    found = []
    for match in re.finditer(re.escape(name.encode()), dsdt):
        for size in range(1, 5):
            pos = match.start() - size
            if dsdt[pos-2:pos] == b"\x5b\x82" and (dsdt[pos] >> 6) + 1 == size:
                body, _ = package(dsdt, pos)
                if body.startswith(name.encode()):
                    found.append(body)
    body, = found
    return body


def dependencies(body):
    start = body.index(b"\x08_DEP") + 5
    assert body[start] in (0x12, 0x13)
    data, _ = package(body, start + 1)
    names = re.findall(rb"\\\._SB_([A-Z0-9_]{4})", data[1:])
    assert len(names) == data[0] and len(data) == 1 + len(names) * 10
    return [name.decode() for name in names]


direct = dependencies(v["gpu_body"])
assert len(set(direct)) == len(direct) == 10
for owner, expected in {"MMU0": "MMU1", "MMU1": "PEP0", "PMIC": "SPMI"}.items():
    assert dependencies(device(owner)) == [expected]
print("Windows boot", v["boot"], "GPU0._DEP", len(direct), "plus PMIC -> SPMI")
for node in direct + ["SPMI"]:
    body = device(node)
    hid = re.search(rb"\x08_HID\rQCOM([0-9A-F]{4})\x00", body[:256])[1].decode()
    uid = re.search(rb"\x08_UID([\x00\x01])", body[:256])
    matches = []
    for path, problem, service, present in re.findall(
            r"^PNP (\S+) problem=(\d+) service=(\S+) present=(\S+)", live, re.M):
        hwid, instance = path.rsplit("\\", 1)
        if hwid != "ACPI\\QCOM" + hid and not hwid.startswith("ACPI\\VEN_QCOM&DEV_" + hid + "&"):
            continue
        if uid and instance != str(uid[1][0]):
            continue
        matches.append((path, problem, service, present))
    (path, problem, service, present), = matches
    assert (problem, present) == ("0", "True")
    print(node, path, service, "problem=" + problem)

# Validate the unified diff in memory only, on both saved source trees.
diff = (here / "gpu-cc-candidate.diff").read_text().splitlines()
assert diff[2] == "@@ -35,3 +35,5 @@" and len(diff) == 8
assert [row[0] for row in diff[3:]] == [" ", " ", "+", "+", " "]
parent, = [row for row in v["resources"] if row["role"] == "GFX_REG_CONT"]
gfx, = [row for row in v["resources"] if row["role"] == "GFX_REGS"]
regs = (root / "work/scout/refs-a650-20261109/kernel/a6xx_gmu.xml").read_text()
word = re.search(r'offset="(0x[0-9a-f]+)" name="GPU_GMU_CX_GMU_ISENSE_CTRL"', regs)[1]
isense = gfx["base"] + int(word, 16) * 4
assert isense == 0x03d7e574
role, = [row for row in v["resources"] if row["role"] == "GPU_CC"]
base, size = role["base"], role["length"]
dts = (root / "work/scout/refs-a650-20261109/kernel/sm8250.dtsi").read_text()
assert f"reg = <0 0x{base:08x} 0 0x{size:x}>;" in dts.split("gpucc: clock-controller@3d90000 {")[1].split("};")[0]
pattern = r'\{"([^"]+)",\s*(0x[\da-fA-F]+),\s*(0x[\da-fA-F]+),'
for tree in ("elish-src", "elish-windows/uefi"):
    src = root / "data/xe" / tree / diff[0][6:]
    rows = src.read_text(encoding="utf-8-sig").splitlines()
    assert rows[34:37] == [s[1:] for s in diff[3:] if s.startswith(" ")]
    rows[34:37] = [s[1:] for s in diff[3:]]
    entries = [(n, int(a, 16), int(b, 16)) for n, a, b in re.findall(pattern, "\n".join(rows))]
    assert len(entries) == 37 and ("SM8250_GPU_CC", base, size) in entries
    cx, length = 0x03d7d000, 0x2000
    assert ("SM8250_GMU_CX", cx, length) in entries
    assert parent["base"] <= cx <= isense <= cx + length - 4 < parent["base"] + parent["length"]
    assert [n for n, a, b in entries if a < cx + length and cx < a + b] == ["SM8250_GMU_CX"]
    assert not (base | size) & 4095 and "ARRAY_SIZE (gMemoryDescriptor)" in "\n".join(rows)
    overlaps = [n for n, addr, length in entries if addr < base + size and base < addr + length]
    assert overlaps == ["SM8250_GPU_CC"]
    for addr in (0x03d91024, 0x03d9106c, 0x03d91078, 0x03d91508, 0x03d91568, 0x03d98004):
        assert base <= addr <= base + size - 4
    print(tree, "PASS in-memory diff, no static overlap, GPU_CC", hex(base), hex(size),
          "CX candidate", hex(cx), hex(length), "ISENSE", hex(isense))
print("No firmware written. Dynamic UEFI mappings, power state, DMA and IRQ routing remain unverified.")
