"""Recheck local driver evidence. No live driver calls."""
from trace import p,b,h,tasks,cs,struct,re
from hashlib import sha256
if not __debug__: raise RuntimeError("run with assertions")
d=(tasks.parent/"dev/d3d-dispfloor/ref-live.dts").read_bytes()
assert sha256(d).hexdigest()=="c2f39056acd365a7f98dfc2ca33d3d0394a91317ef28557ecd41a32f9afd7f3e"
print("qcpep",h,"DTS",sha256(d).hexdigest())
def u32(i):return struct.unpack_from("<I",b,i)[0]
def u64(i):return struct.unpack_from("<Q",b,i)[0]
table=u64(0x18a6c8)-p.OPTIONAL_HEADER.ImageBase
assert u32(0x18a6a8)==2 and table==0x19ff10
for i,(drv,base,offset,active) in enumerate([(2,0x18220000,0xd00,2),(9,0xaf20000,0x1c00,0)]):
    r=table+i*0x50
    assert (u32(r),u64(r+0x30),u64(r+0x38))==(drv,base,0)
    block=d.decode().splitlines()[5867:5876] if not i else d.decode().splitlines()[6810:6819]
    def prop(key):
        payload=next(line for line in block if line.strip().startswith(key+" ="))
        return [int(x,0) for x in re.search(r"<([^>]+)>",payload)[1].split()]
    j=prop("qcom,drv-id")[0]
    assert prop("reg")[2*j:2*j+2]==[base,0x10000]
    assert prop("qcom,tcs-offset")==[offset] and prop("qcom,tcs-config")[:2]==[2,active]
    print("Windows ID",drv,"DTS drv-id",j,"ACTIVE",active,"TCS",hex(base+offset),"IRQ_STATUS",hex(base+offset+4))
p.parse_data_directories(directories=[1])
imports={i.address-p.OPTIONAL_HEADER.ImageBase:i.name for lib in p.DIRECTORY_ENTRY_IMPORT for i in lib.imports}
assert imports[0x16a350]==b"KeWaitForSingleObject" and imports[0x16a318]==b"KeSetEvent"
for a,s in {
0x112be0:"ldr x10, [x9, #0x38]",0x112be8:"add x0, x10, #0xd04",0x112bec:"cmp w8, #2",
0x112ba0:"mov x7, #0x1c04",0x112bf4:"add x0, x10, x7",
0x12e61c:"adrp x7, #0x1d4000",0x12e630:"bl #0x12f4c0",0x12e638:"cbnz w14, #0x12e654",
0x12e640:"mov w9, #2",0x12e648:"str w9, [x7, #0xe70]",0x12f1c0:"ldr w0, [x8, #0xe70]",
0x12f4e0:"cmp w8, #4",0x12f4ec:"str x8, [x1]",0x12f4f4:"str x9, [x1, #8]",
0x12e85c:"bl #0x1308a8",0x130b4c:"bl #0x133250",0x1333b0:"bl #0x10dd18",
0x1333bc:"csel w22, w0, w22, ne",0x133660:"mov w1, w22",0x133664:"bl #0x10cf40",
0x10d068:"bl #0x112c68",0x112d6c:"bl #0x109378",0x109394:"ldr x8, [x8, #0x350]",
0x10d818:"bl #0x112a60",0x10d824:"bl #0x1128b0",0x112970:"bl #0x1091d0",
0x109334:"ldr x8, [x8, #0x318]"}.items():
    i=next(cs.disasm(b[a:a+4],a))
    assert i.mnemonic+" "+i.op_str==s,(hex(a),i.mnemonic,i.op_str)
assert all("x7" not in i.op_str and "w7" not in i.op_str for i in cs.disasm(b[0x12f4c0:0x12f5c4],0x12f4c0))
assert 0x112a5c+4*struct.unpack_from("<b",b,0x112a5d)[0]==0x112958
print("PASS conversion failure -> status 2; conditional wait and event signal paths verified statically")
print("No device access. Live grant, callback selection and hardware ACK remain unconfirmed.")
