from trace import b,cs,h
if not __debug__: raise RuntimeError("assertions required")
print(h)
for a,op in {
0x103124:"bl #0x102b58",0x102cc0:"mov x8, x21",0x102cc4:"add x9, x8, #0x90",
0x102cc8:"stp xzr, xzr, [x8], #0x10",0x102cd0:"b.ne #0x102cc8",
0x102cd8:"adrp x9, #0x102000",0x102cdc:"add x9, x9, #0xa90",0x102cf0:"str x9, [x21, #0x88]",
0x107e10:"orr w9, w8, #1",0x107e14:"str w9, [x21, #0x80]",0x107e50:"ldr x20, [x21, #0x88]",
0x107e7c:"blr x20",0x102aa8:"ldr w8, [x19, #0x80]",0x102ab4:"bl #0x107af0",
0x102acc:"bl #0x1079c0",0x102ae0:"bl #0x107af0",0x102aec:"str x8, [x19, #0x88]",
0x107ca0:"cbz w1, #0x107ca8",0x107ca4:"b #0x107af0",0x107cb4:"b #0x1079c0",
0x107b08:"mov x21, x0",0x107b88:"ldr x8, [x23, #0x28]",0x107b90:"ldr x19, [x8]",
0x107ba0:"mov x1, x21",0x107ba8:"blr x19",0x107bec:"ldr w9, [x21, #0x80]",
0x107c30:"cbz x22, #0x107c58",0x107c3c:"bl #0x1081f0",0x107c80:"mov x0, x21",
0x107c84:"bl #0x1079c0",0x1079d0:"mov x19, x0",0x1079e0:"str wzr, [x19, #0x80]",
0x108200:"mov x22, x1",0x108240:"ldr w8, [x20, #0x98]",0x108244:"tbz w8, #2, #0x10828c",
0x108270:"mov x1, x22",0x108274:"add x0, x19, #0x58",0x108278:"bl #0x108430",
0x108288:"ret ",0x1082c0:"mov x0, x22",0x1082c4:"bl #0x1079c0",
0x10844c:"mov x19, x0",0x108454:"mov x23, x1",0x1084a8:"stp xzr, x23, [x0]",
0x1084c0:"str x0, [x19, #8]"
}.items():
    i=next(cs.disasm(b[a:a+4],a))
    assert i.mnemonic+" "+i.op_str==op,(a,i.mnemonic,i.op_str)
print("PASS initial clear through +80 and initial +88 dispatch 102a90")
print("PASS direct callback 107ba8 precedes clear via 107c84 -> 1079e0. No-change branch 107cb4 also clears.")
print("PASS transaction branch tests resource +98 bit 2. Clear path 1082c4 or retain client at transaction +58.")
print("Static branch evidence only. No live dispatch target or deferred completion time inferred.")
