"""Build unsigned CONTROL only: loaded pass-through trampoline, no IRQ counter.

No signing, deployment, or device access. FWT3 is not an HFI measurement.
"""
from pathlib import Path
import hashlib
import json
import struct
import pefile
from capstone import Cs, CS_ARCH_ARM, CS_ARCH_ARM64, CS_MODE_THUMB, CS_MODE_MCLASS, CS_MODE_ARM
from firmware_layout import parse_blocks, address_to_offset

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
OUT = HERE / 'fwt3-control'
SOURCE_HASH = '9a261773186e662603fb1478be184de0dee5418571c00edf02a55b2f9a6020ce'
FW_HASH = 'df79fa8482fcc7587bb239b9c9e2b24bce4729893b990fe3f82b30da8175b01c'
HOOK, CAVE, RESUME = 0x1c84, 0x9e00, 0x1c88


def gate(ok, message):
    if not ok:
        raise ValueError(message)


def branch(source, destination):
    delta = destination - source - 4
    gate(delta % 2 == 0 and -(1 << 24) <= delta < (1 << 24), 'branch range')
    s, i1, i2 = (delta >> 24) & 1, (delta >> 23) & 1, (delta >> 22) & 1
    return struct.pack('<HH', 0xf000 | s << 10 | (delta >> 12) & 0x3ff,
                       0x9000 | (i1 ^ s ^ 1) << 13 | (i2 ^ s ^ 1) << 11 | (delta >> 1) & 0x7ff)


def main():
    source = (ROOT / 'work/dev/p1x/qcdxkm8250-s4a-p1x.unsigned.sys').read_bytes()
    fw = (ROOT / 'work/dev/d6-gpu/a650_gmu.bin').read_bytes()
    digest = lambda data: hashlib.sha256(data).hexdigest()
    gate(digest(source) == SOURCE_HASH, 'p1x SHA256 mismatch')
    gate(digest(fw) == FW_HASH, 'firmware SHA256 mismatch')
    blocks = parse_blocks(fw)
    hook_offset = address_to_offset(blocks, HOOK, 4)
    gate(fw[hook_offset:hook_offset + 4] == bytes.fromhex('04480068'), 'hook bytes')
    code = [b for b in blocks if b.address == 0x4000 and b.size][0]
    gate(code.size == 0x55d0, 'original code payload size')
    allocation = [b for b in blocks if b.address == 0x4000 and not b.size]
    gate(len(allocation) == 1 and allocation[0].kind == 1 and allocation[0].value == 0x8000,
         'expected code allocation metadata')
    # ldr r0,[pc,#4]; ldr r0,[r0]; b.w RESUME; original INFO_0 literal.
    stub = bytes.fromhex('01480068') + branch(CAVE + 4, RESUME) + struct.pack('<I', 0x1807e66c)
    gate(len(stub) == 12, 'stub size')
    new_size = CAVE + len(stub) - code.address
    gate(new_size <= allocation[0].value, 'extended payload exceeds declared allocation')
    end = code.payload + code.size
    extended = bytearray(fw[:end] + bytes(new_size - code.size) + fw[end:])
    struct.pack_into('<I', extended, code.header + 4, new_size)
    new_blocks = parse_blocks(extended)
    stub_offset = address_to_offset(new_blocks, CAVE, len(stub))
    extended[stub_offset:stub_offset + len(stub)] = stub
    extended[hook_offset:hook_offset + 4] = branch(HOOK, CAVE)
    # All other payloads retain their destination and exact bytes; no counter writes.
    for old, new in zip(blocks, new_blocks):
        gate((old.address, old.kind, old.value) == (new.address, new.kind, new.value), 'block identity changed')
        if old.header != code.header and old.address != 0x400:
            gate(old.size == new.size and fw[old.payload:old.payload + old.size] ==
                 extended[new.payload:new.payload + new.size], 'unrelated payload changed')
    md = Cs(CS_ARCH_ARM, CS_MODE_THUMB | CS_MODE_MCLASS)
    md.detail = True
    jump = list(md.disasm(extended[hook_offset:hook_offset + 4], HOOK))
    gate(len(jump) == 1 and jump[0].mnemonic == 'b.w' and jump[0].operands[0].imm == CAVE, 'hook decode')
    instructions = list(md.disasm(stub[:8], CAVE))
    gate([(i.mnemonic, i.op_str) for i in instructions] ==
         [('ldr', 'r0, [pc, #4]'), ('ldr', 'r0, [r0]'), ('b.w', '#0x1c88')], 'stub decode')
    pe = pefile.PE(data=source)
    gate(pe.OPTIONAL_HEADER.DATA_DIRECTORY[4].Size == 0, 'source must be unsigned')
    offset = pe.get_offset_from_rva(0x171790)
    capacity = 0x32ed * 4
    gate(offset == 0x16fb90 and len(extended) <= capacity, 'embedded slot capacity')
    gate(source[offset:offset + len(fw)] == fw, 'embedded original firmware')
    gate(not any(source[offset + len(fw):offset + capacity]), 'embedded tail is not empty')
    length_offset = pe.get_offset_from_rva(0x2bbc24)
    gate(struct.unpack_from('<I', source, length_offset)[0] == 0x52851277, 'original mov w23 length')
    gate(len(extended) % 4 == 0 and len(extended) // 4 <= 0xffff, 'firmware DWORD length')
    word = 0x52800000 | (len(extended) // 4) << 5 | 23
    arm64 = Cs(CS_ARCH_ARM64, CS_MODE_ARM)
    length_disasm = list(arm64.disasm(struct.pack('<I', word), 0x2bbc24))[0]
    gate(length_disasm.mnemonic == 'mov' and length_disasm.op_str == f'w23, #{len(extended)//4:#x}', 'length instruction decode')
    result = bytearray(source)
    result[offset:offset + capacity] = extended + bytes(capacity - len(extended))
    struct.pack_into('<I', result, length_offset, word)
    checksum_offset = pe.OPTIONAL_HEADER.get_field_absolute_offset('CheckSum')
    updated = pefile.PE(data=result)
    struct.pack_into('<I', result, checksum_offset, updated.generate_checksum())
    gate(len(result) == len(source), 'PE size changed')
    changes = [i for i, (a, b) in enumerate(zip(source, result)) if a != b]
    gate(all(offset <= i < offset + capacity or length_offset <= i < length_offset + 4 or
             checksum_offset <= i < checksum_offset + 4 for i in changes), 'unexpected PE changes')
    gate(pefile.PE(data=result).verify_checksum(), 'PE checksum')
    manifest = {
        'purpose': 'FWT3 control: explicit loaded pass-through trampoline, no IRQ counter',
        'status': 'UNSIGNED OFFLINE CANDIDATE; runtime not tested; not an HFI IRQ measurement',
        'source_sha256': SOURCE_HASH, 'original_fw_sha256': FW_HASH,
        'firmware_sha256': digest(extended), 'driver_sha256': digest(result),
        'firmware_size': hex(len(extended)), 'length_dwords': hex(len(extended)//4),
        'code_size_before': hex(code.size), 'code_size_after': hex(new_size),
        'hook': hex(HOOK), 'cave': hex(CAVE), 'resume': hex(RESUME),
        'counter': None, 'length_rva': '0x2bbc24', 'length_instruction': hex(word),
        'changed_pe_bytes': len(changes),
        'stub_disassembly': [f'{i.address:#x}: {i.mnemonic} {i.op_str}' for i in instructions],
        'limitations': ['Allocation metadata is not runtime execution proof.',
                        'Full cause of FAR 0xc000 not established.',
                        'Require independent artifact review before signing or deployment.'],
    }
    OUT.mkdir(exist_ok=True)
    (OUT / 'a650_gmu.fwt3-control.bin').write_bytes(extended)
    (OUT / 'qcdxkm8250-s4a-fwt3-control.unsigned.sys').write_bytes(result)
    (OUT / 'MANIFEST.json').write_text(json.dumps(manifest, indent=2) + '\n', encoding='utf-8')
    print(json.dumps(manifest, indent=2))


if __name__ == '__main__':
    main()
