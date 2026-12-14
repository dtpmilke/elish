from pathlib import Path
from capstone import Cs, CS_ARCH_ARM64, CS_MODE_ARM
from capstone.arm64_const import ARM64_INS_ADR, ARM64_INS_ADRP, ARM64_INS_ADD, ARM64_OP_REG, ARM64_OP_IMM
import pefile

root = Path(__file__).resolve().parent
image = root / "abl-elish-a-000000b8.efi"
pe = pefile.PE(str(image), fast_load=True)
targets = {
    0x47e90: "get-reboot-reason failure",
    0x47ef5: "unsupported reason default",
    0x47f93: "keypress and reason",
    0xb3d7c: "exaid branch",
    0xb3d94: "recovery branch",
    0xbc412: "Android boot mode",
    0xbc42c: "charger boot mode",
    0xbc4e9: "skip initramfs",
    0xbc5ed: "force normal boot",
    0xbc8d8: "read Virtual A/B message from misc",
    0xbc964: "read misc error",
    0xbc98b: "load misc error",
    0xbd702: "bootable active slot check",
    0xbdaa0: "bootable active slot retry",
    0xbdacd: "retry not decremented",
    0xbe211: "active slot and priority",
    0xbe283: "first boot default A",
    0xbe2b3: "no active slot",
    0xbe2d8: "slot attributes",
    0xc136c: "Fastboot set_active command",
    0xc1443: "Fastboot reboot-exaid command",
}
md = Cs(CS_ARCH_ARM64, CS_MODE_ARM)
md.detail = True
md.skipdata = True
code = next(section for section in pe.sections if section.Name.rstrip(b"\x00") == b".text")
recent_pages = {}
for insn in md.disasm(code.get_data(), code.VirtualAddress):
    if not insn.id:
        continue
    operands = insn.operands
    target = None
    if insn.id in (ARM64_INS_ADR, ARM64_INS_ADRP) and operands[1].type == ARM64_OP_IMM:
        if insn.id == ARM64_INS_ADR:
            target = operands[1].imm
        else:
            recent_pages[operands[0].reg] = (insn.address, operands[1].imm)
    elif (insn.id == ARM64_INS_ADD and len(operands) == 3
          and operands[1].type == ARM64_OP_REG and operands[2].type == ARM64_OP_IMM):
        anchor = recent_pages.get(operands[1].reg)
        if anchor and insn.address - anchor[0] <= 24:
            target = anchor[1] + operands[2].imm
    if target in targets:
        print(f"rva=0x{insn.address:x} text=0x{target:x} {targets[target]} {insn.mnemonic} {insn.op_str}")
