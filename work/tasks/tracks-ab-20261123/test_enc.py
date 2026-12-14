import capstone

md = capstone.Cs(capstone.CS_ARCH_ARM64, capstone.CS_MODE_ARM)

tests = [
    (bytes.fromhex("e8030c2a"), "mov w8, w12"),
    (bytes.fromhex("e803092a"), "mov w8, w9"),
    (bytes.fromhex("1f2003d5"), "nop")
]

for b, expected in tests:
    insn = list(md.disasm(b, 0))[0]
    print(f"{b.hex()} -> {insn.mnemonic} {insn.op_str} (expected: {expected})")
