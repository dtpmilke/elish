from trace import b,cs,h,tasks
import json
if not __debug__:raise RuntimeError("asserts required")
print(h)
for a,op in {
0x12e854:"ldr w1, [x19, #0x80]",0x12e85c:"bl #0x1308a8",
0x12f104:"mov w1, #1",0x12f108:"bl #0x1308a8",
0x1308c8:"mov w23, w1",0x130b44:"mov w1, w23",0x130b4c:"bl #0x133250",
0x133270:"mvn w8, w1",0x133274:"and w21, w8, #1",0x133288:"ands w23, w1, #2",
0x133290:"b.ne #0x1333c4",0x133324:"mov x4, #0xc",0x133338:"add x5, sp, #0x14",
0x133380:"cmp w9, w10",0x13338c:"orr w8, w15, #0x40000000",
0x133390:"strb w21, [x13, x5]",0x1333ac:"mov x1, sp",0x1333b0:"bl #0x10dd18",
0x10dd48:"mov x20, x1",0x10e1f4:"mov x2, x20",0x10e200:"bl #0x113998",
0x1139d8:"bl #0x113808",0x113830:"mov x24, x2",0x1138a4:"mov x9, #0xc",
0x1138b8:"ldr w9, [x9, #8]",0x1138c0:"str w9, [x10, #8]",
0x113924:"ldrb w8, [sp, #0x18]",0x11392c:"cmp w8, #0",0x113934:"cset w10, ne",
0x11393c:"str w10, [x9, #4]",0x113c54:"mov x0, x19",0x113c64:"bl #0x112640",
0x112700:"bl #0x111f00",0x111f30:"mov x23, x0",0x1120e0:"ldr w10, [x9, #4]",
0x1120e8:"and w11, w10, #1",0x1120f0:"orr w1, w12, w11, lsl #8"
}.items():
    i=next(cs.disasm(b[a:a+4],a))
    assert i.mnemonic+" "+i.op_str==op,(a,i.mnemonic,i.op_str)
db=json.loads((tasks/"gpu0-trial-20261213/end-to-end/pep-ddr-owner/elish-icb-topology.json").read_text())["bcm"]
for n,a,v in (("MC0",0x50000,0),("SH0",0x50004,1),("ACV",0x5007c,11)):
    row=db[n]
    assert row[0]=="apps_rsc" and row[2]==a and row[5]==v
    print(n,hex(a),"VCD",v)
print("PASS group end on branch 13333c: flag bit 1 clear, type=(~flags)&1. Flags 0 -> 10108, 1 -> 10008.")
print("Static only. GPU client flags and actual Windows grouping unknown.")
