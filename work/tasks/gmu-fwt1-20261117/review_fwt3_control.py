"""Independent artifact review. Does not import the builder or its parser."""
from pathlib import Path
import hashlib
import struct
import pefile
from capstone import Cs, CS_ARCH_ARM, CS_MODE_THUMB, CS_MODE_MCLASS, CS_ARCH_ARM64, CS_MODE_ARM

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]

def parse(blob):
    cursor = 0
    records = []
    while cursor < len(blob):
        assert len(blob) - cursor >= 16
        address, size, kind, value = struct.unpack_from('<4I', blob, cursor)
        end = cursor + 16 + size
        assert size % 4 == 0 and end <= len(blob)
        records.append((address, size, kind, value, blob[cursor+16:end], cursor))
        cursor = end
    assert cursor == len(blob)
    return records

def get(records, addr, length):
    hits = [(r, addr-r[0]) for r in records if r[1] and r[0] <= addr and addr+length <= r[0]+r[1]]
    assert len(hits) == 1
    r, delta = hits[0]
    return r[4][delta:delta+length]

def branch_target(code, source):
    first, second = struct.unpack('<HH', code)
    assert first & 0xf800 == 0xf000 and second & 0xd000 == 0x9000
    s = first >> 10 & 1
    i1, i2 = (~(second >> 13 ^ s)) & 1, (~(second >> 11 ^ s)) & 1
    delta = s << 24 | i1 << 23 | i2 << 22 | (first & 0x3ff) << 12 | (second & 0x7ff) << 1
    if s:
        delta -= 1 << 25
    return source + 4 + delta

def checksum(data, skip):
    # PE checksum, independent of pefile.generate_checksum used by builder.
    total = 0
    for pos in range(0, len(data), 2):
        word = int.from_bytes(data[pos:pos+2], 'little') if not skip <= pos < skip+4 else 0
        total += word
        total = (total & 0xffff) + (total >> 16)
    total = (total & 0xffff) + (total >> 16)
    return (total & 0xffff) + len(data)

original = (ROOT/'work/dev/d6-gpu/a650_gmu.bin').read_bytes()
source = (ROOT/'work/dev/p1x/qcdxkm8250-s4a-p1x.unsigned.sys').read_bytes()
new = (HERE/'fwt3-control/a650_gmu.fwt3-control.bin').read_bytes()
driver = (HERE/'fwt3-control/qcdxkm8250-s4a-fwt3-control.unsigned.sys').read_bytes()
sha = lambda b: hashlib.sha256(b).hexdigest()
assert sha(original) == 'df79fa8482fcc7587bb239b9c9e2b24bce4729893b990fe3f82b30da8175b01c'
assert sha(source) == '9a261773186e662603fb1478be184de0dee5418571c00edf02a55b2f9a6020ce'
assert sha(driver) == 'ccee343ff9ce132ba10bf90fee759e980facb0135c3a063d1c2ea0818bc04f87'
before, after = parse(original), parse(new)
assert len(before) == len(after) == 16
assert len(new) == 0xaa88 and len(new)-len(original) == 0x83c
for a, b in zip(before, after):
    assert (a[0],a[2],a[3]) == (b[0],b[2],b[3])
    if a[0] == 0x4000 and a[1]:
        assert a[1] == 0x55d0 and b[1] == 0x5e0c
        assert a[4] == b[4][:a[1]]
        assert not any(b[4][a[1]:0x5e00])
    elif a[0] == 0x400 and a[1]:
        differences = [i for i,(x,y) in enumerate(zip(a[4],b[4])) if x != y]
        assert a[1] == b[1] and differences == list(range(0x1884,0x1888))
    else:
        assert a[:5] == b[:5]
assert get(before,0x1c84,4).hex() == '04480068'
assert branch_target(get(after,0x1c84,4),0x1c84) == 0x9e00
stub = get(after,0x9e00,12)
assert stub[:4].hex() == '01480068'
assert branch_target(stub[4:8],0x9e04) == 0x1c88
assert struct.unpack('<I',stub[8:])[0] == 0x1807e66c
assert ((0x9e00+4)&~3) + (struct.unpack('<H',stub[:2])[0] & 0xff)*4 == 0x9e08
assert get(before,0x1c98,4) == stub[8:]
assert get(before,0x1c88,0x14) == get(after,0x1c88,0x14)
assert get(before,0x10004478,24) == get(after,0x10004478,24)
assert get(before,0x10004500,4) == get(after,0x10004500,4)
pe = pefile.PE(data=source)
assert pe.OPTIONAL_HEADER.DATA_DIRECTORY[4].VirtualAddress == 0
assert pe.OPTIONAL_HEADER.DATA_DIRECTORY[4].Size == 0
slot = pe.get_offset_from_rva(0x171790)
length_offset = pe.get_offset_from_rva(0x2bbc24)
check_offset = pe.OPTIONAL_HEADER.get_field_absolute_offset('CheckSum')
assert slot == 0x16fb90
assert source[slot:slot+len(original)] == original
assert driver[slot:slot+len(new)] == new
capacity = 0x32ed * 4
assert len(new) <= capacity and not any(driver[slot+len(new):slot+capacity])
assert len(source) == len(driver)
assert struct.unpack_from('<I',source,length_offset)[0] == 0x52851277
word = struct.unpack_from('<I',driver,length_offset)[0]
assert word & 0xffe0001f == 0x52800017
assert (word >> 5 & 0xffff) * 4 == len(new)
assert struct.unpack_from('<I',driver,check_offset)[0] == checksum(driver,check_offset)
assert all(slot <= i < slot+capacity or length_offset <= i < length_offset+4 or check_offset <= i < check_offset+4
           for i,(a,b) in enumerate(zip(source,driver)) if a != b)
print('PASS: independent parse, all 16 block identities, real payload contents, hook and control stub')
print('PASS: source/output hashes, PE embedded payload, MOVZ length, manual PE checksum, bounded diff')
print('firmware SHA256:',sha(new))
print('driver SHA256:',sha(driver))
md=Cs(CS_ARCH_ARM,CS_MODE_THUMB|CS_MODE_MCLASS)
for instruction in md.disasm(stub[:8],0x9e00):
    print(hex(instruction.address), instruction.mnemonic, instruction.op_str)
md64=Cs(CS_ARCH_ARM64,CS_MODE_ARM)
for instruction in md64.disasm(driver[length_offset:length_offset+4],0x2bbc24):
    print(hex(instruction.address), instruction.mnemonic, instruction.op_str)
print('ACCEPT: unsigned offline candidate only; runtime not tested; no IRQ measurement')
