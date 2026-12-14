"""Offline p1x retention address audit. No patch, device, or signing operations."""
from pathlib import Path
import hashlib
import json
import struct
import pefile
from capstone import Cs, CS_ARCH_ARM64, CS_MODE_ARM
from capstone.arm64 import ARM64_OP_IMM

ROOT=Path(__file__).resolve().parents[4]
PATH=ROOT/'work/dev/p1x/qcdxkm8250-s4a-p1x.unsigned.sys'
blob=PATH.read_bytes()
assert hashlib.sha256(blob).hexdigest()=='9a261773186e662603fb1478be184de0dee5418571c00edf02a55b2f9a6020ce'
pe=pefile.PE(data=blob)
md=Cs(CS_ARCH_ARM64,CS_MODE_ARM)
md.detail=True
md.skipdata=True
print('INPUT',PATH,'SHA256',hashlib.sha256(blob).hexdigest())
def dump(start,length):
    off=pe.get_offset_from_rva(start)
    print(f'\n=== RVA {start:#x} FILE {off:#x} ===')
    for ins in md.disasm(blob[off:off+length],start):
        print(f'{ins.address:08x} {ins.bytes.hex()} {ins.mnemonic:9s} {ins.op_str}')
for start,length in [(0x2aee00,0xd0),(0x2bc680,0x90),(0x21e28,0x210),(0x22348,0x30),(0x2b4df0,0x90),(0x2b69a0,0x30),(0x2bd12c,0x58)]:
    dump(start,length)
direct=[]
for section in pe.sections:
    if not section.Characteristics&0x20000000:
        continue
    for ins in md.disasm(section.get_data(),section.VirtualAddress):
        if ins.id and ins.mnemonic in ('ldr','adr') and any(o.type==ARM64_OP_IMM and o.imm==0x22360 for o in ins.operands):
            direct.append((hex(ins.address),ins.bytes.hex(),ins.mnemonic,ins.op_str))
print('\nDIRECT_LITERAL_XREFS',json.dumps(direct,indent=2))
for value in [0x3e100,0x1e730,0x5002b2]:
    offsets=[i for i in range(0,len(blob)-3,4) if struct.unpack_from('<I',blob,i)[0]==value]
    print('ALIGNED_WORD',hex(value),[(hex(i),hex(pe.get_rva_from_offset(i))) for i in offsets])
for value in [0x22360,pe.OPTIONAL_HEADER.ImageBase+0x22360]:
    offsets=[i for i in range(0,len(blob)-7,4) if struct.unpack_from('<Q',blob,i)[0]==value]
    print('ALIGNED_QWORD_POINTER',hex(value),[hex(i) for i in offsets])
print('LIMIT direct literal/ADR and aligned pointer xrefs only; arbitrary computed indirect references are not exhaustively proved absent')
start,end=0x21e28,0x22354
off=pe.get_offset_from_rva(start)
insns={i.address:i for i in md.disasm(blob[off:off+end-start],start) if i.id}
edges={a:set() for a in insns}
for a,i in insns.items():
    fall=a+4
    branch_targets=[o.imm for o in i.operands if o.type==ARM64_OP_IMM and start<=o.imm<end]
    if i.mnemonic=='b': edges[a].update(branch_targets)
    elif i.mnemonic.startswith('b.') or i.mnemonic in ('cbz','cbnz','tbz','tbnz'):
        edges[a].update(branch_targets)
        if fall in insns: edges[a].add(fall)
    elif i.mnemonic not in ('ret','br') and fall in insns:
        edges[a].add(fall)
reachable=set()
todo=[start]
while todo:
    a=todo.pop()
    if a not in reachable:
        reachable.add(a); todo.extend(edges[a]-reachable)
dom={a:({start} if a==start else set(reachable)) for a in reachable}
changed=True
while changed:
    changed=False
    for a in reachable-{start}:
        parents=[p for p in reachable if a in edges[p]]
        d={a}|set.intersection(*(dom[p] for p in parents))
        if d!=dom[a]:dom[a]=d;changed=True
assert 0x21e50 in dom[0x22000]
writes=[]
for a in sorted(reachable):
    i=insns[a]
    regs=i.regs_access()[1]
    if any(i.reg_name(r) in ('w24','x24') for r in regs):
        writes.append((hex(a),i.mnemonic,i.op_str))
print('W24_LOCAL_WRITES',writes)
print('W24_SET1_DOMINATES_22000',0x21e50 in dom[0x22000],'; interprocedural assumption=AAPCS callee-saved x24')
incoming=[]
for sec in pe.sections:
    if sec.Characteristics&0x20000000:
        for i in md.disasm(sec.get_data(),sec.VirtualAddress):
            if i.id and i.mnemonic in ('b','bl') and not start<=i.address<end:
                for op in i.operands:
                    if op.type==ARM64_OP_IMM and start<=op.imm<end:
                        incoming.append((hex(i.address),i.mnemonic,hex(op.imm)))
print('EXTERNAL_DIRECT_B_BL_TO_STOP_FUNCTION',incoming)
for address in [0x2bc6d0,0x22360,0x22000]:
    pos=pe.get_offset_from_rva(address)
    print('DESIGN_SITE',hex(address),'FILE',hex(pos),'ORIGINAL',blob[pos:pos+4].hex())
assert struct.unpack_from('<Q',blob,pe.get_offset_from_rva(0x22360))[0]==0x3e100
print('LITERAL_22360_QWORD',hex(struct.unpack_from('<Q',blob,pe.get_offset_from_rva(0x22360))[0]))
for prefix in ['fwt3c-20261118','fwt4a-20261118','fwt4b-post-20261118']:
    path=ROOT/'work/runs'/(prefix+'-H.bin')
    if path.exists():
        data=path.read_bytes()
        print('SAVED_H',prefix,'SHA256',hashlib.sha256(data).hexdigest(),
              {hex(o):hex(struct.unpack_from('<I',data,o)[0]) for o in [0x1138,0x1198,0x15c8,0x15cc]})
