"""Unsigned offline pair: identical firmware extent, pass-through vs IRQ journal."""
from pathlib import Path
import hashlib
import json
import struct
import subprocess
import pefile
from capstone import Cs, CS_ARCH_ARM, CS_MODE_THUMB, CS_MODE_MCLASS
from firmware_layout import parse_blocks, address_to_offset
from build_fwt3_control import branch

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
LLVM = Path('C:/Program Files/LLVM/bin')
sha = lambda data: hashlib.sha256(data).hexdigest()

def main():
    asm = HERE / 'fwt4-journal-stub.S'
    obj, elf, binary = [HERE / ('fwt4-journal-stub.' + x) for x in ['o', 'elf', 'bin']]
    commands = [
        [str(LLVM/'clang.exe'), '--target=armv7m-none-eabi', '-c', str(asm), '-o', str(obj)],
        [str(LLVM/'ld.lld.exe'), '--image-base=0', '-Ttext=0x9e00', '--defsym=journal=0x22a5',
         '--defsym=resume=0x1c89', '-e', '_start', str(obj), '-o', str(elf)],
        [str(LLVM/'llvm-objcopy.exe'), '-O', 'binary', '--only-section=.text', str(elf), str(binary)],
    ]
    for command in commands:
        subprocess.run(command, check=True, capture_output=True, text=True)
    stub = binary.read_bytes()
    assert len(stub) == 0x34
    md = Cs(CS_ARCH_ARM, CS_MODE_THUMB | CS_MODE_MCLASS)
    instructions = list(md.disasm(stub[:0x2a], 0x9e00))
    assert [i.op_str for i in instructions if i.mnemonic == 'bl'] == ['#0x22a4']
    assert instructions[-1].mnemonic == 'b.w' and instructions[-1].op_str == '#0x1c88'
    assert struct.unpack_from('<II', stub, 0x2c) == (0x1807e66c, 0x48464934)
    source = (ROOT/'work/dev/p1x/qcdxkm8250-s4a-p1x.unsigned.sys').read_bytes()
    original = (ROOT/'work/dev/d6-gpu/a650_gmu.bin').read_bytes()
    assert sha(source) == '9a261773186e662603fb1478be184de0dee5418571c00edf02a55b2f9a6020ce'
    assert sha(original) == 'df79fa8482fcc7587bb239b9c9e2b24bce4729893b990fe3f82b30da8175b01c'
    blocks = parse_blocks(original)
    code = next(b for b in blocks if b.address == 0x4000 and b.size)
    allocation = next(b for b in blocks if b.address == 0x4000 and not b.size)
    assert code.size == 0x55d0 and allocation.value == 0x8000
    new_size = 0x9e00 + len(stub) - code.address
    assert new_size <= allocation.value
    hook = address_to_offset(blocks, 0x1c84, 4)
    assert original[hook:hook+4] == bytes.fromhex('04480068')
    end = code.payload + code.size
    template = bytearray(original[:end] + bytes(new_size-code.size) + original[end:])
    struct.pack_into('<I', template, code.header+4, new_size)
    mapped = parse_blocks(template)
    cave = address_to_offset(mapped, 0x9e00, len(stub))
    template[hook:hook+4] = branch(0x1c84, 0x9e00)
    control = bytes.fromhex('01480068') + branch(0x9e04, 0x1c88) + struct.pack('<I', 0x1807e66c)
    variants = {'control': control + bytes(len(stub)-len(control)), 'journal': stub}
    pe = pefile.PE(data=source)
    assert pe.OPTIONAL_HEADER.DATA_DIRECTORY[4].Size == 0
    slot = pe.get_offset_from_rva(0x171790)
    capacity = 0x32ed*4
    length_offset = pe.get_offset_from_rva(0x2bbc24)
    checksum_offset = pe.OPTIONAL_HEADER.get_field_absolute_offset('CheckSum')
    assert source[slot:slot+len(original)] == original
    assert not any(source[slot+len(original):slot+capacity])
    assert struct.unpack_from('<I', source, length_offset)[0] == 0x52851277
    manifests = {}
    for name, payload in variants.items():
        fw = bytearray(template)
        fw[cave:cave+len(stub)] = payload
        assert len(fw) % 4 == 0 and len(fw) <= capacity
        for old, new in zip(blocks, mapped):
            assert (old.address, old.kind, old.value) == (new.address, new.kind, new.value)
            if old.size and old.address not in (0x400, 0x4000):
                assert old.size == new.size and original[old.payload:old.payload+old.size] == fw[new.payload:new.payload+new.size]
        driver = bytearray(source)
        driver[slot:slot+capacity] = fw + bytes(capacity-len(fw))
        length_word = 0x52800000 | ((len(fw)//4) << 5) | 23
        struct.pack_into('<I', driver, length_offset, length_word)
        struct.pack_into('<I', driver, checksum_offset, pefile.PE(data=driver).generate_checksum())
        assert pefile.PE(data=driver).verify_checksum()
        changed = [i for i, (a,b) in enumerate(zip(source, driver)) if a != b]
        assert all(slot <= i < slot+capacity or length_offset <= i < length_offset+4 or checksum_offset <= i < checksum_offset+4 for i in changed)
        out = HERE / ('fwt4-' + name)
        out.mkdir(exist_ok=True)
        (out/'a650_gmu.bin').write_bytes(fw)
        (out/'qcdxkm8250.unsigned.sys').write_bytes(driver)
        manifest = {
            'status': 'UNSIGNED OFFLINE CANDIDATE; not independently accepted or run',
            'variant': name, 'source_sha256': sha(source), 'original_fw_sha256': sha(original),
            'firmware_sha256': sha(fw), 'driver_sha256': sha(driver), 'stub_sha256': sha(payload),
            'firmware_size': len(fw), 'length_instruction': hex(length_word),
            'hook': '0x1c84', 'cave': '0x9e00', 'code_payload_size': new_size,
            'journal_type': '0x21' if name == 'journal' else None,
            'journal_marker_a': '0x48464934' if name == 'journal' else None,
            'journal_b': 'raw INTR_INFO_0 before ACK' if name == 'journal' else None,
            'limitations': ['Logger adds timer MMIO/BASEPRI/scheduler effects; not transparent.',
                            'No periodic wakeup and no independent execution heartbeat.',
                            'IRQ count need not equal message count; an IRQ can service multiple messages.'],
        }
        (out/'MANIFEST.json').write_text(json.dumps(manifest, indent=2)+'\n')
        manifests[name] = manifest
    print(json.dumps(manifests, indent=2))

if __name__ == '__main__':
    main()
