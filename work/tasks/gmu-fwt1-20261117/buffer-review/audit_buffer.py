from pathlib import Path
import sys, struct, hashlib
from capstone import Cs, CS_ARCH_ARM, CS_MODE_THUMB, CS_MODE_MCLASS

here=Path(__file__).resolve().parent
sys.path.insert(0, str(here.parent))
from firmware_layout import parse_blocks,address_to_offset
root=here.parents[3]
fw=(root/'work/dev/d6-gpu/a650_gmu.bin').read_bytes()
print('FW_SHA256',hashlib.sha256(fw).hexdigest())
blocks=parse_blocks(fw)
md=Cs(CS_ARCH_ARM,CS_MODE_THUMB|CS_MODE_MCLASS);md.detail=True
for b in blocks:
    if not b.size: continue
    print('PAYLOAD',hex(b.address),hex(b.size),'file',hex(b.payload))
    # Bounded raw-data search only: literals/pointers are not dataflow proof.
    for p in range(b.payload,b.payload+b.size-3,2):
        v=struct.unpack_from('<I',fw,p)[0]
        if 0xe000ed90<=v<=0xe000edb0:
            print('RAW_MPU_LITERAL',hex(b.address+p-b.payload),hex(v))
        if 0x95d0<=v<0xc000:
            print('RAW_CODE_TAIL_VALUE',hex(b.address+p-b.payload),hex(v))
for a,n,label in [(0x400,0x140,'STARTUP'),(0x2110,0x38,'LOG_SLOT'),(0x2330,0x6c,'LOG_HEAD'),(0x22a4,0x74,'LOGGER')]:
    off=address_to_offset(blocks,a,n)
    print('\n'+label)
    for i in md.disasm(fw[off:off+n],a):print(f'{i.address:#06x} {i.bytes.hex():10} {i.mnemonic:8} {i.op_str}')
for a,n,label in [(0x1500,0x180,'MPU_INIT'),(0x1c9c,0x50,'MPU_RUNTIME')]:
    off=address_to_offset(blocks,a,n)
    print('\n'+label)
    for i in md.disasm(fw[off:off+n],a):print(f'{i.address:#06x} {i.bytes.hex():10} {i.mnemonic:8} {i.op_str}')
for a,n in [(0x10004110,0x20),(0x100042cc,0x10),(0x10004ec0-0x20,0x20)]:
    off=address_to_offset(blocks,a,n)
    print('INIT_DATA',hex(a),fw[off:off+n].hex())
for a in [0x1ce0,0x1ce4,0x1ce8,0x1674,0x1678]:
    print('LITERAL',hex(a),hex(struct.unpack_from('<I',fw,address_to_offset(blocks,a,4))[0]))
print('MPU_TABLE')
for idx in range(8):
    a=0x100040d0+idx*8
    base,attr=struct.unpack_from('<2I',fw,address_to_offset(blocks,a,8))
    print(idx,hex(a),f'RBAR={base:#010x}',f'RASR={attr:#010x}',f'AP={(attr>>24)&7}',f'XN={(attr>>28)&1}',f'en={attr&1}',f'log2size={((attr>>1)&31)+1}')
print('SCATTERLOAD_TABLE')
for a in range(0x3adc,0x3b0c,16):
    print(hex(a),*(hex(v) for v in struct.unpack_from('<4I',fw,address_to_offset(blocks,a,16))))
