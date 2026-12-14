"""Audit the built image and carrier without invoking the builder or a target."""
import hashlib
import json
from pathlib import Path
import struct
import sys

from capstone import Cs, CS_ARCH_ARM, CS_MODE_MCLASS, CS_MODE_THUMB
import pefile

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path.insert(0, str(ROOT / "work/tasks/gmu-fwt1-20261117"))
from firmware_layout import parse_blocks, address_to_offset


def check(ok, message):
    if not ok:
        raise ValueError(message)


def audit():
    candidate = HERE / "candidate"
    fw = (candidate / "a650_gmu.bin").read_bytes()
    driver = (candidate / "qcdxkm8250.unsigned.sys").read_bytes()
    stock = (ROOT / "work/dev/d6-gpu/a650_gmu.bin").read_bytes()
    source = (ROOT / "work/dev/p1x/qcdxkm8250-s4a-p1x.unsigned.sys").read_bytes()
    manifest = json.loads((candidate / "manifest.json").read_text())
    for data, key in [(fw, "firmware_sha256"), (driver, "driver_sha256"), (stock, "stock_firmware"),
                      (source, "source_driver")]:
        check(hashlib.sha256(data).hexdigest() == manifest[key], key)
    blocks = parse_blocks(fw)
    sites = {0x1c84: 4, 0x6616: 4, 0x6628: 6, 0x6636: 4, 0x666a: 4, 0x6676: 4}
    touched = {a+i for a, n in sites.items() for i in range(n)}
    for orig, new in zip(parse_blocks(stock), blocks, strict=True):
        check((orig.address, orig.kind, orig.value) == (new.address, new.kind, new.value), "block descriptor")
        if orig.address == 0x4000 and orig.size:
            check(orig.size < new.size <= 0x8000, "loaded extent")
        else:
            check(orig.size == new.size, "unrelated block resized")
        changed = {orig.address+i for i in range(orig.size) if stock[orig.payload+i] != fw[new.payload+i]}
        check(changed <= touched, "unexpected change to stock payload")
    pe = pefile.PE(data=driver)
    capacity = 0x32ed*4
    slot = pe.get_offset_from_rva(0x171790)
    length = pe.get_offset_from_rva(0x2bbc24)
    checksum = pe.OPTIONAL_HEADER.get_field_absolute_offset("CheckSum")
    check(driver[slot:slot+capacity] == fw.ljust(capacity, b"\0"), "embedded image")
    check(struct.unpack_from("<I", driver, length)[0] == 0x52800017 | ((len(fw)//4) << 5), "loader length")
    restored = bytearray(driver)
    for offset, size in [(slot, capacity), (length, 4), (checksum, 4)]:
        restored[offset:offset+size] = source[offset:offset+size]
    check(restored == source and pe.verify_checksum(), "PE changed outside firmware slot, length or checksum")

    md = Cs(CS_ARCH_ARM, CS_MODE_MCLASS | CS_MODE_THUMB)
    def ops(addr, n):
        offset = address_to_offset(blocks, addr, n)
        return list(md.disasm(fw[offset:offset+n], addr))
    def signature(addr, n):
        return [(op.mnemonic, op.op_str) for op in ops(addr, n)]
    check(signature(0x6600, 6) == [
        ("push.w", "{r4, r5, r6, r7, r8, sb, sl, lr}"), ("sub", "sp, #0x48")], "Q0 frame")
    check(signature(0x6106, 4) == signature(0x619a, 4) == [("bl", "#0x700c")], "caller identity")
    check(signature(0x7014, 4) == [("b.w", "#0x6600")], "LR-preserving tail")
    check(signature(0x6612, 4) == [("ldrd", "r2, r3, [r7, #0x28]")], "raw index load")
    check(signature(0x6674, 2) == [("str", "r0, [r7, #0x28]")], "original read store")

    # Enumerate every reachable forward path of each added trace site. The only
    # subroutine treated as opaque is the existing type-0x21 logger.
    expected = {
        0x1c84: ({0x1c88}, {1, 10}), 0x6616: ({0x661a}, {2, 7, 8, 9}),
        0x6628: ({0x662e}, {3}), 0x6636: ({0x663a}, {6}),
        0x666a: ({0x666e}, {5}), 0x6676: ({0x667a, 0x66a0}, {4}),
    }
    for addr, (exits, tags) in expected.items():
        first = ops(addr, sites[addr])[0]
        check(first.mnemonic == "b.w", "site transfer")
        entry = int(first.op_str[1:], 0)
        pending, visited, returns, lows = [entry], set(), set(), set()
        while pending:
            pc = pending.pop()
            if pc in visited:
                continue
            visited.add(pc)
            if pc in exits:
                returns.add(pc)
                continue
            check(entry <= pc < 0xc000, "unexpected trace exit")
            op = ops(pc, 4)[0]
            if op.mnemonic == "bl":
                check(op.op_str == "#0x22a4", "unexpected trace call")
                check(signature(pc-4, 4) == [("movt", "r1, #0x5239")], "tag prefix")
                low = ops(pc-8, 4)[0]
                check(low.mnemonic == "movw" and low.op_str.startswith("r1, #"), "tag suffix")
                lows.add(int(low.op_str.split("#")[1], 0))
            if op.mnemonic in ("b", "b.w", "bne", "beq", "cbnz"):
                pending.append(int(op.op_str.split("#")[-1], 0))
            if op.mnemonic not in ("b", "b.w"):
                pending.append(pc+op.size)
        check((returns, lows) == (exits, tags), "unexpected tag or resume set")
        if addr != 0x1c84:
            code = [signature(pc, 4)[0] for pc in visited - returns]
            # 32 bytes of observer save + 72 bytes of locals + 28 within callee-save frame.
            for instruction in [("ldr", "r0, [sp, #0x84]"), ("movw", "r1, #0x610b"), ("movw", "r1, #0x619f")]:
                check(instruction in code, "missing caller filter")
    return dict(verified_sites=len(sites), original_read_store="0x6674", firmware_bytes=len(fw),
                firmware_sha256=manifest["firmware_sha256"], driver_sha256=manifest["driver_sha256"])


if __name__ == "__main__":
    print(json.dumps(audit(), indent=2))
