from trace import b,cs,h,tasks,p,struct
from hashlib import sha256
if not __debug__:raise RuntimeError("asserts required")
print(h)
for a,op in {
0x132724:"mov w8, #8",0x132728:"add x2, sp, #8",0x132738:"bl #0x114600",
0x11461c:"mov x22, x2",0x114804:"ldrh w9, [x12, #0xc]",
0x114808:"ldrh w8, [x11, #0x16]",0x114810:"mov x0, x22",
0x114814:"add x8, x9, x8",0x114818:"add x9, x8, x10",0x11481c:"add x1, x9, #0x90",
0x114820:"bl #0x12e0",0x132754:"ldrb w9, [sp, #0xe]",0x132760:"stp w8, w9, [x19, #0x14]",
0x133378:"ldr w9, [x7, #0x18]",0x13337c:"ldr w10, [x8, #0x18]",
0x133380:"cmp w9, w10",0x13338c:"orr w8, w15, #0x40000000",
0x991e0:"add x9, x8, #0x54",0x991e8:"add x8, x8, #0x48",0x991ec:"ldr w1, [x9]",
0x991f4:"bl #0x103b10",0x103b1c:"ldr w8, [x0, #0x80]",0x103b20:"orr w9, w8, w1",
0x103b24:"str w9, [x0, #0x80]",0x99358:"bl #0x103610",0x103664:"bl #0x107df0",
0x107e10:"orr w9, w8, #1",0x107e14:"str w9, [x21, #0x80]",0x1079e0:"str wzr, [x19, #0x80]",
0x12e5a0:"mov x19, x1",0x12e80c:"ldr x19, [sp, #0x20]",0x12e854:"ldr w1, [x19, #0x80]"
}.items():
    i=next(cs.disasm(b[a:a+4],a))
    assert i.mnemonic+" "+i.op_str==op,(a,i.mnemonic,i.op_str)
assert struct.unpack_from("<Q",b,0x1c5b70)[0]==p.OPTIONAL_HEADER.ImageBase+0x12e580
raw=(tasks/"a650-v0733/tests/board-reference.bin").read_bytes()
assert sha256(raw).hexdigest()=="810173ae2234c646155e60cf513a96104a441f967ee3560bdeba9d2cd6c0d17a"
db=raw[:4096]
rows={}
for j in range(8):
    t,start,aux,n=struct.unpack_from("<4H",db,8+16*j)
    if t!=5:continue
    for k in range(n):
        name,addr,size,off=struct.unpack_from("<8s8xIHH",db,144+start+24*k)
        if name.rstrip(b"\0") not in (b"MC0",b"SH0",b"ACV"):continue
        assert size==8
        rows[name.rstrip(b"\0").decode()]=(addr,db[144+aux+off+6])
assert rows=={"MC0":(0x50000,0),"SH0":(0x50004,1),"ACV":(0x5007c,11)}
print("PASS AUX byte 6 -> BCM +0x18, distinct groups",rows)
print("PASS BUSARB +0x54 OR into client +0x80, release sets bit 0. GPU runtime field value unknown.")
