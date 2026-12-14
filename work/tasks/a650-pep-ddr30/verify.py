"""Offline only. Pin instruction windows and distinguish ID lookup from barrier wake."""
from trace import b,cs,h,p,struct
if not __debug__:raise RuntimeError("run without -O")
print("qcpep",h)
def check(a, expected):
    i=next(cs.disasm(b[a:a+4],a))
    assert i.mnemonic+" "+i.op_str==expected,(hex(a),i.mnemonic,i.op_str)
for a,v in {
0x10d51c:"cmp w8, #2",0x10d524:"add x0, x9, #0xd04",0x10d52c:"mov x8, #0x1c04",
0x10d538:"and w9, w0, #0xf",0x10d564:"sub w15, w9, w8",0x10d5a0:"sub w20, w15, w8",
0x10d724:"mov x11, #0x18",0x10d72c:"madd x1, x9, x11, x8",0x10d734:"cmp w9, #1",
0x10d740:"ldr x8, [x1, #0x10]",0x10d74c:"ldr x23, [x8, #0x10]",0x10d754:"ldr w20, [x8, #0x18]",
0x10d75c:"bl #0x111db0",0x10d760:"cbz w20, #0x10d97c",0x10d7d4:"ldr x11, [x23, #0x10]",
0x10d7e8:"cmp w8, w20",0x10d7ec:"b.eq #0x10d808",0x10d80c:"cbnz w8, #0x10d828",
0x10d818:"bl #0x112a60",0x10d824:"bl #0x1128b0",
0x112b4c:"str w8, [x0, #0x34]",0x112b60:"mov w8, #-1",0x112b64:"str w8, [x0, #0x34]",
0x10d05c:"mov w2, #1",0x112ce0:"str w23, [x19, #0x18]",0x112ce8:"str w22, [x19]",
0x1128ec:"ldr w10, [x21, #0x18]",0x1128f4:"tst w8, #0xfffffffd",
0x112900:"ldr w8, [x25, #0x34]",0x112904:"cmp w23, w8",0x112908:"b.lo #0x112920",
0x11290c:"tst w10, #0xfffffffd",0x112918:"cmp w23, w26",0x11291c:"b.ne #0x112a24",
0x112970:"bl #0x1091d0",0x109334:"ldr x8, [x8, #0x318]"}.items():check(a,v)
p.parse_data_directories(directories=[1])
imports={i.address-p.OPTIONAL_HEADER.ImageBase:i.name for lib in p.DIRECTORY_ENTRY_IMPORT for i in lib.imports}
assert imports[0x16a318]==b"KeSetEvent"
assert [0x112a5c+4*v for v in struct.unpack_from("<4b",b,0x112a5c)]==[0x112958]*2+[0x112938]*2
print("PASS slot -> client + 32-bit ID -> exact queue lookup -> removal and wake checks")
print("PASS event modes 0/1 and callback modes 2/3. Mode 1 compares unsigned requested ID below queue head.")
print("Static only. No vendor completion exported to the custom driver.")
for a,v in {
0x10d75c:"bl #0x111db0",0x111e34:"bl #0x113f48",0x114078:"mov w27, #1",
0x11408c:"cmp w9, #2",0x114090:"b.ne #0x114168",0x1140dc:"mul x10, x26, x8",
0x1140e0:"mov x13, #0x2a0",0x1140ec:"mov x14, #0x14",0x114110:"add x0, x10, #0xd40",
0x114120:"bl #0xfe678",0xfe67c:"ldr w8, [x0]",0xfe684:"ldr w0, [sp]",
0x114128:"ldr w11, [x24, #0x18]",0x114140:"cmp w8, w11",0x114144:"b.eq #0x11415c",
0x11415c:"strb w27, [x10, #8]",0x114160:"str w0, [x10, #4]",
0x114204:"b.lo #0x11407c",0x10d808:"ldrb w8, [x10, #8]",0x10d80c:"cbnz w8, #0x10d828"
}.items():check(a,v)
print("PASS type 2 reads response into request+4 and sets byte +8, skipping normal removal/wake in this IRQ path")
