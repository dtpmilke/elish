from pathlib import Path
import hashlib, struct
import capstone
import pefile

ROOT=Path(__file__).resolve().parent
ORIG=ROOT.parents[2]/'gpu-wddm-from-scratch-20261206/render-only-arm64/qcdx-kd-rev011e/qcdx-gmu-diagnostic.unsigned.sys'
EXPECTED='369036721afff77b8d215465f701e648b11bf1ac4a48c38aecbc8426a41d09c2'
BW_HASH='786c0524e114a6999e43488da3bcec27a04d10fcf93d71c526df52da6c58b573'
def sha(b): return hashlib.sha256(b).hexdigest()
def align(n,a): return (n+a-1)//a*a
def jump(a,b):
    n=b-a
    assert n%4==0 and -(1<<27)<=n<1<<27
    return 0x14000000|((n//4)&0x03ffffff)
def word(b,i): return struct.unpack_from('<I',b,i)[0]
def pword(b,i,w): struct.pack_into('<I',b,i,w)

b=ORIG.read_bytes()
assert sha(b)==EXPECTED
packet=(ROOT/'expected-archive.bin').read_bytes()
assert sha(packet)==BW_HASH and len(packet)==640
w=struct.unpack('<160I',packet)
assert w[:8]==(0xfff0a003,11,2,3,1,1,0x500a4,0x50074)
assert w[24:27]==(0x50000,0x50004,0x5007c)
assert not any(w[8:12]) and not any(w[27:32])
obj=(ROOT/'thunks.obj').read_bytes()
assert struct.unpack_from('<H',obj,0)[0]==0xaa64
assert obj[20:28]==b'.text\0\0\0'
length,off,reloc=struct.unpack_from('<III',obj,36)
assert not reloc and off+length<=len(obj)
raw=obj[off:off+length]
assert raw.endswith(packet) and raw.count(packet)==1
# LLVM assembler emits no absolute addresses. All original-driver edges
# are explicit typed branch relocations below.
st=raw[:-640]
pe=pefile.PE(data=b,fast_load=True)
sec=pe.sections[-1]
assert sec.Name==b'.gmudiag' and sec.Characteristics==0x60000020
assert not pe.OPTIONAL_HEADER.DATA_DIRECTORY[4].Size
ro, rv=sec.PointerToRawData,sec.VirtualAddress
assert ro+sec.SizeOfRawData==len(b)
at=align(sec.Misc_VirtualSize,16)
start=rv+at
dis=capstone.Cs(capstone.CS_ARCH_ARM64,capstone.CS_MODE_LITTLE_ENDIAN)
def di(rva):
    i,=dis.disasm(pe.get_data(rva,4),rva)
    return i
for a in (0x2bcd98,0x2bce14):
    assert di(a).mnemonic=='cbz'
fail1=int(di(0x2bcd98).op_str.split('#')[1],16)
fail2=int(di(0x2bce14).op_str.split('#')[1],16)
assert rv<=fail1<rv+at and rv<=fail2<rv+at
d={1:0x2bcda4,2:0x2bcd9c,3:fail1,4:0x2bd0d4,5:fail2,6:0x2bce18}
code=bytearray(raw)
fix={}
for i in dis.disasm(st,start):
    if i.mnemonic=='brk':
        n=int(i.op_str.lstrip('#'),0)
        assert n in d and n not in fix
        fix[n]=i.address
        pword(code,i.address-start,jump(i.address,d[n]))
assert set(fix)==set(d)
exit_gate=fix[3]+4
i,=dis.disasm(code[exit_gate-start:exit_gate-start+4],exit_gate)
assert i.mnemonic=='cbz' and i.op_str.startswith('w19,')
out=bytearray(b[:ro+at])
out.extend(code)
virt=at+len(code)
sz=align(virt,pe.OPTIONAL_HEADER.FileAlignment)
out.extend(bytes(sz-virt))
pword(out,sec.get_field_absolute_offset('Misc_VirtualSize'),virt)
pword(out,sec.get_field_absolute_offset('SizeOfRawData'),sz)
for field,value in {
  'SizeOfImage':align(rv+virt,pe.OPTIONAL_HEADER.SectionAlignment),
  'SizeOfCode':pe.OPTIONAL_HEADER.SizeOfCode+sz-sec.SizeOfRawData,
  'CheckSum':0
}.items():pword(out,pe.OPTIONAL_HEADER.get_field_absolute_offset(field),value)
for a,t in ((0x2bcd98,start),(0x2bce14,exit_gate)):
    pword(out,pe.get_offset_from_rva(a),jump(a,t))
pword(out,pe.OPTIONAL_HEADER.get_field_absolute_offset('CheckSum'),
      pefile.PE(data=out,fast_load=True).generate_checksum())
c=pefile.PE(data=out,fast_load=True)
assert c.verify_checksum()
for s in pe.sections[:-1]:
    begin,end=s.PointerToRawData,s.PointerToRawData+s.SizeOfRawData
    allowed={pe.get_offset_from_rva(a)+j for a in (0x2bcd98,0x2bce14) for j in range(4)}
    assert all(j in allowed for j in range(begin,end) if b[j]!=out[j])
assert c.get_data(start+len(st),640)==packet
assert c.get_data(rv,sec.Misc_VirtualSize)==pe.get_data(rv,sec.Misc_VirtualSize)
for a,t in [*zip(fix.values(),(d[k] for k in fix)),(0x2bcd98,start),(0x2bce14,exit_gate)]:
    q,=dis.disasm(c.get_data(a,4),a)
    assert q.mnemonic=='b' and int(q.op_str[1:],16)==t
(ROOT/'qcdx-elish-a003-probe.unsigned.offline.sys').write_bytes(out)
print('PASS: original integrity, exact board votes and archived wait, six checked edges, existing diagnostic cave preserved, PE checksum')
print(sha(out))

