"""Verify the r19 passive observer sources against archived signed code and KD evidence."""
import hashlib
import json
import re
import struct
from pathlib import Path

import capstone
import pefile

HERE = Path(__file__).resolve().parent
RUNS = HERE.parent
IMAGE = RUNS / "hfi1r16/candidate/qcdxkm8250.signed.sys"
EXPECTED_SHA256 = "dde785bc8eb26de4a57b6856cf3c8a87af8cfd9630a3d047ea0515c3f9878ee1"


def verify():
    raw = IMAGE.read_bytes()
    digest = hashlib.sha256(raw).hexdigest()
    if digest != EXPECTED_SHA256:
        raise ValueError("unexpected signed image")
    pe = pefile.PE(data=raw)
    dis = capstone.Cs(capstone.CS_ARCH_ARM64, capstone.CS_MODE_LITTLE_ENDIAN)
    evidence = {}

    def check(rva, expected):
        data = pe.get_data(rva, 4)
        ins = next(dis.disasm(data, rva))
        decoded = (ins.mnemonic + " " + ins.op_str).strip()
        if decoded != expected:
            raise ValueError(f"RVA {rva:x}: expected {expected}, decoded {decoded}")
        evidence[hex(rva)] = {"bytes": data.hex(), "decoded": decoded}

    sites = {
        0x18330: "stp x19, x20, [sp, #-0x50]!",
        0x18520: "ldr w8, [x22, #0x9c]", 0x18524: "cbz w8, #0x186b4",
        0x1853c: "bl #0x19e88", 0x18550: "cbnz w0, #0x18574",
        0x18570: "b #0x186b4", 0x18588: "bl #0x19c28",
        0x1859c: "cbnz w0, #0x185c0", 0x185bc: "b #0x186b4",
        0x185c0: "adrp x8, #0x14a000", 0x185c4: "ldr x8, [x8, #0x10]",
        0x185c8: "blr x8", 0x185cc: "uxtb w8, w0", 0x185d0: "cbnz w8, #0x18624",
        0x185ec: "bl #0x19018", 0x19050: "mov x25, x0",
        0x1907c: "cbz x20, #0x199a4", 0x19080: "cbz x5, #0x199a4",
        0x19084: "ldr x8, [x25]", 0x19088: "ldr x19, [x8, #0x18]",
        0x19098: "add x1, sp, #0x78", 0x1909c: "mov x0, x25",
        0x190a0: "blr x19", 0x190a4: "mov w23, #1",
        0x1fc68: "mov x7, x0", 0x1fc6c: "mov x4, x1",
        0x1fc70: "mov w5, #1", 0x1fc94: "mov w5, #0", 0x1fd34: "mov w0, w5",
        0x1fbf0: "ldr x8, [x13, x12]", 0x1fbfc: "ldr w8, [x9, #4]",
        0x1fc00: "ldr w9, [x13, x12]", 0x1fc04: "orr x8, x9, x8, lsl #32",
        0x1fc08: "str x8, [x2]", 0x18d0c: "ldr w9, [x9, w11, uxtw #2]",
        0x18d10: "str w9, [x2]",
        0x2b61f8: "ldr x11, [x21, #0x10]", 0x2b621c: "bl #0x22648",
        0x2b6228: "stp x24, x11, [x19, #0x18]", 0x2b6230: "add x8, x21, #0x280",
        0x2b6238: "stp x8, x25, [x19, #0x50]", 0x2b62d4: "str x19, [x21, #0x13b8]",
        0x29a1a4: "ldr x0, [x21, #0x638]", 0x29a1ac: "blr x19",
    }
    for rva, expected in sites.items():
        check(rva, expected)
    # Resolve the interposed direct call in the constructor. It must preserve x11.
    leaf = list(dis.disasm(pe.get_data(0x22648, 0x3c), 0x22648))
    if leaf[-1].mnemonic != "ret" or any(
        ins.mnemonic not in {"mov", "str", "stur", "adrp", "add", "ret"}
        or re.search(r"\b[wx]11\b", ins.op_str) for ins in leaf
    ):
        raise ValueError("constructor helper no longer preserves x11")
    fields = [
        ("rb_base", 0x1fca8, 0x800, 0, 8), ("ib1_base", 0x1fcb8, 0x928, 0x18, 8),
        ("ib2_base", 0x1fcc8, 0x92b, 0x28, 8), ("rb_ctl", 0x1fcd8, 0x802, 0x14, 4),
        ("rb_rptr", 0x1fce8, 0x806, 0xc, 4), ("rb_wptr", 0x1fcf8, 0x807, 8, 4),
        ("ib1_rem_dwords", 0x1fd08, 0x92a, 0x20, 4), ("ib2_rem_dwords", 0x1fd18, 0x92d, 0x30, 4),
    ]
    for name, call, register, offset, width in fields:
        check(call - 12, "ldr x0, [x7, #0x20]")
        imm = str(offset) if offset < 10 else hex(offset)
        check(call - 8, f"add x2, x4, #{imm}" if offset else "mov x2, x4")
        check(call - 4, f"mov w1, #{hex(register)}")
        check(call, "bl #0x1fb70" if width == 8 else "bl #0x18ca0")

    base = pe.OPTIONAL_HEADER.ImageBase
    vt_rva = struct.unpack("<Q", pe.get_data(0x14c288, 8))[0] - base
    imports = {i.address - base: dll.dll.decode() + "!" + i.name.decode()
               for dll in pe.DIRECTORY_ENTRY_IMPORT for i in dll.imports if i.name}
    if vt_rva != 0x1fc60 or imports[0x14a010].lower() != "hal.dll!kegetcurrentirql":
        raise ValueError("unexpected callback target or IRQL import")
    epoch = json.loads((RUNS / "hang6-20261118-capture-epoch.json").read_text())
    host = (RUNS / "hang6-20261118-H.bin").read_bytes()
    owner = int(epoch["HAddress"], 16)
    table = struct.unpack_from("<Q", host, 0x10)[0]
    if hashlib.sha256(host).hexdigest() != epoch["sha256"]["H"] or table - 0x10 == owner:
        raise ValueError("historical owner regression fixture mismatch")
    log = (RUNS / "hfi1r18/kd-01/run-kd.log").read_text(errors="replace").splitlines()
    start = log.index("R16_FIRST_ENGINE0")
    end = log.index("R16_POST_CAPTURE_END", start + 1)
    window = log[start:end+1]
    return {"image_sha256": digest, "instructions": evidence, "irql_import": imports[0x14a010],
            "vtable_callback_rva": hex(vt_rva),
            "register_reads": [{"field": name, "register_index": hex(reg), "bytes": width,
                                "stack_offset": hex(0x78 + offset), "call_rva": hex(call)}
                               for name, call, reg, offset, width in fields],
            "historical_owner_example": {"source": "hang6-20261118-H.bin", "sha256": epoch["sha256"]["H"],
                                          "owner": hex(owner), "register_map": hex(table),
                                          "r18_owner_formula_result": hex(table-0x10)},
            "r18": {"first_marker_line": start+1, "post_end_line": end+1,
                    "wer_0xc0000099_lines": [i for i, line in enumerate(window, start+1)
                                              if "WerLiveKernelCreateReport failed, status 0xc0000099" in line],
                    "accepted_cp_samples": sum("R17_CP_REGS H=" in line for line in window)}}


if __name__ == "__main__":
    print(json.dumps(verify(), indent=2))
