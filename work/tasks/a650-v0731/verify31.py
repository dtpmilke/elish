from trace import b,cs,h
if not __debug__: raise RuntimeError("requires asserts")
print(h)
for a,op in {
0x1120ac:"mov w12, #8",0x1120b0:"movk w12, #1, lsl #16",
0x1120c8:"cmp w9, #2",0x1120cc:"b.ne #0x112104",
0x1120e0:"ldr w10, [x9, #4]",0x1120e8:"and w11, w10, #1",
0x1120ec:"mov x10, #0x14",0x1120f0:"orr w1, w12, w11, lsl #8",
0x1120fc:"add x0, x10, #0xd30",0x112100:"b #0x112140",
0x112140:"bl #0xfe898",0x11408c:"cmp w9, #2",
0x114090:"b.ne #0x114168",0x11415c:"strb w27, [x10, #8]",
0x114160:"str w0, [x10, #4]",0x10d80c:"cbnz w8, #0x10d828"
}.items():
    i=next(cs.disasm(b[a:a+4],a))
    assert i.mnemonic+' '+i.op_str==op,(a,i.mnemonic,i.op_str)
def message(t):return 8 | 1<<16 | (t&1)<<8
assert message(1)==0x10108 and message(2)==0x10008
print("PASS DRV2 path 1120ac: odd type -> 10108, type 2 -> 10008. Type 2 response path is separate.")
print("No live command type, DDR ownership or hardware ACK inferred.")
