"""Emulate the assembled branches, supplying synthetic firmware CPU state."""

import argparse
from pathlib import Path

from capstone import CS_ARCH_ARM64, CS_MODE_ARM, Cs
from unicorn import UC_ARCH_ARM64, UC_HOOK_CODE, UC_MODE_ARM, Uc
from unicorn.arm64_const import (
    UC_ARM64_REG_LR,
    UC_ARM64_REG_PC,
    UC_ARM64_REG_X0,
    UC_ARM64_REG_X1,
    UC_ARM64_REG_X2,
    UC_ARM64_REG_X3,
    UC_ARM64_REG_X9,
)


CODE = 0x100000
RETURN = 0x101000
FD = 0x9FC00000
ARGS = (0x200000, 1, 2, 3)
ARG_REGISTERS = (UC_ARM64_REG_X0, UC_ARM64_REG_X1, UC_ARM64_REG_X2, UC_ARM64_REG_X3)


def execute(image, current_el, sctlr, daif):
    cpu = Uc(UC_ARCH_ARM64, UC_MODE_ARM)
    cpu.mem_map(CODE, 0x2000)
    cpu.mem_map(FD, 0x1000)
    cpu.mem_write(CODE, image)
    cpu.reg_write(UC_ARM64_REG_LR, RETURN)
    for reg, value in zip(ARG_REGISTERS, ARGS):
        cpu.reg_write(reg, value)

    system_registers = {"currentel": current_el, "sctlr_el1": sctlr,
                        "sctlr_el2": sctlr, "daif": daif}
    system_reads = {}
    decoder = Cs(CS_ARCH_ARM64, CS_MODE_ARM)
    for insn in decoder.disasm(image, CODE):
        if insn.mnemonic == "mrs":
            destination, register = insn.op_str.lower().split(", ")
            assert destination == "x9" and register in system_registers
            system_reads[insn.address] = system_registers[register]
    assert len(system_reads) == len(system_registers)

    def visit(emu, pc, _size, _context):
        if pc in (FD, RETURN):
            emu.emu_stop()
        elif pc in system_reads:
            emu.reg_write(UC_ARM64_REG_X9, system_reads[pc])
            emu.reg_write(UC_ARM64_REG_PC, pc + 4)

    cpu.hook_add(UC_HOOK_CODE, visit)
    cpu.emu_start(CODE, 0, count=32)
    return cpu.reg_read(UC_ARM64_REG_PC), tuple(cpu.reg_read(reg) for reg in ARG_REGISTERS)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("binary", type=Path, help="raw .text from handoff.o")
    image = parser.parse_args().binary.read_bytes()
    for el in (4, 8):
        for daif in (0x1C0, 0x3C0):
            assert execute(image, el, 0, daif) == (FD, (ARGS[0], 0, 0, 0))
    for el, sctlr, daif in (
        (12, 0, 0x3C0), (4, 1, 0x3C0), (8, 4, 0x3C0),
        (8, 0x1000, 0x3C0), (4, 0, 0x380), (8, 0, 0),
    ):
        assert execute(image, el, sctlr, daif) == (RETURN, (1, *ARGS[1:]))
    print("PASS ARM64 handoff: EL1/EL2, FD address, register ABI, invalid CPU states")


if __name__ == "__main__":
    main()
