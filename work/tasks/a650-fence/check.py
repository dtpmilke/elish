"""Compare saved QCDX diagnostics. No target access."""
from pathlib import Path
import re
import sys
from collections import namedtuple

tasks = Path(__file__).resolve().parents[1]
runs = tasks.parent / "runs"
sys.path.insert(0, str(tasks/"a650-pep-id"))
from inspect_pep import cs, load

def check(condition, label):
    if not condition:
        raise ValueError(label)

_, buf, digest = load("QCDX")
check(digest == "30D72E11DC727BF30CD55786F6908720338BCEA988383E924CEE0F9B446F26B6",digest)
print("QCDX",digest)
for pc, expected in {
    0x2aecd4:"adrp x9, #0x17000",0x2aecd8:"add x9, x9, #0xf80",
    0x2aecdc:"stp x8, x9, [x19, #0x20]",0x141e8:"ldr x19, [x21, #0x30]",
    0x17fdc:"ldr x19, [x20, #0x1258]",0x17ff0:"mov x1, x21",0x17ff8:"blr x19",
    0x2b72fc:"adrp x9, #0x1d000",0x2b7300:"add x9, x9, #0x1c0",
    0x2b730c:"str x9, [x0, #0x1258]",0x1d1d8:"mov x19, x1",
    0x3c14:"mov w5, w10",0x3c18:"mov w4, w19",0x3c1c:"mov w3, w12",0x3c24:"mov w0, #0x5ab",
    0x1b2bc:"ldr x8, [x20, #0x298]",0x1b2c0:"ldr w21, [x8]",0x1b2c4:"ldr w22, [x8, #8]",
    0x1b514:"tbz w8, #9, #0x1b73c",0x1b520:"ldr w8, [x8, #0x208c]",
    0x1b69c:"tbz w19, #7, #0x1b6d4",0x1b6ac:"ldr w8, [x9, #0x2424]",
    0x1b6cc:"mov w0, #0xadb",0x1b76c:"tbz w8, #0x17, #0x1b79c",
    0x1b78c:"mov w2, w22",0x1b790:"mov w1, w21",0x1b794:"mov w0, #0xafb",
    0x1d280:"bl #0x1aff8",0x1d284:"cbnz w0, #0x1d2a4",0x1d288:"ldr x8, [x20, #0x298]",
    0x1d290:"ldr w9, [x8]",0x1d294:"stp w9, w10, [x19, #0x18]",
    0x1d29c:"orr w9, w8, #2",0x1d2a0:"str w9, [x19]",
    0x14240:"add x1, sp, #0x160",0x14248:"blr x19",0x144b4:"add x3, sp, #0x160",
    0x144c8:"bl #0x15f00",0x15f14:"mov x10, x3",0x15f60:"ldr w8, [x10]",
    0x16040:"tbz w8, #1, #0x16064",0x16044:"ldr w2, [x10, #0x18]",
    0x1605c:"mov w0, #0x2fb7",0x16060:"bl #0x10920",
}.items():
    _, _, op, args = next(cs.disasm_lite(buf[pc:pc+4],pc))
    check(op+" "+args == expected, hex(pc))
    print(hex(pc),expected)

Event = namedtuple("Event","ticks seq caller args code level slot")
def ring(name,level):
    suffix = ("R" if name=="e1cw" else "r")+str(level)
    lines = (runs/f"{name}-brk-ring.{suffix}.log").read_text().splitlines()
    words = []
    for line in lines[1:-1]:
        addr,*data = line.split()
        pos = int(addr.replace(chr(96),""),16)
        if not words:
            start = pos
        check(pos==start+len(words)*4 and len(data)==4, line)
        words.extend(int(w,16) for w in data)
    check(len(words)==(2560,480)[level],(name,level,len(words)))
    for i in range(0,len(words),10):
        lo,hi,seq,caller,*args,code = words[i:i+10]
        yield Event(lo+(hi<<32),seq,caller,args,code,level,i//10)

for name in ("e1cu","e1cv","e1cw"):
    events = list(ring(name,0))
    if name=="e1cw":
        events.extend(ring(name,1))
    events.sort(key=lambda e:e.seq)
    check(len({e.seq for e in events})==len(events),name)
    hangs = [e for e in events if e.code==0xafb]
    base = hangs[0].caller-0x1b79c
    check(base%65536==0,name)
    origin = next(e.ticks for e in events if e.code in (0xadb,0xafb))
    print(name,"records",len(events),"base low32",hex(base),"time from first ADB/AFB at assumed 19.2 MHz")
    if name=="e1cw":
        saved = (runs/"e1cw-brk-ring.txt").read_text().splitlines()
        rows = [s for s in saved if s.startswith("seq=")]
        decoded = [f"seq={e.seq} L{e.level} slot={e.slot} ts={e.ticks:x} callerRVA={e.caller-base:x} ID={e.code:x} args="+" ".join(f"{x:x}" for x in e.args) for e in events]
        check(rows==decoded,"saved decode mismatch")
    for i,e in enumerate(events):
        if e.code in (0xadb,0x2fb7,0x5ab,0x5b9,0x5d4,0xafb,0x2858,0x2882,0x497,0xbd3,0x79f):
            print(f"{e.seq} L{e.level}:{e.slot} {(e.ticks-origin)/19_200_000:+.9f}s RVA={e.caller-base:x} ID={e.code:x}",*(f"{v:x}" for v in e.args))
        if e.code==0xafb:
            after = events[i+1]
            check(e.caller-base==0x1b79c and after.code==0x2fb7 and after.caller-base==0x16064 and
                  after.args[1]==e.args[0] and after.seq==e.seq+1, (name,e))
    last = hangs[-1]
    timeout = [e for e in events if e.code==0x497 and e.seq<last.seq][-3:]
    check(len(timeout)==3 and [e.args[0] for e in timeout]==list(range(timeout[0].args[0],timeout[0].args[0]+3)),name)
    watchdog = next(e for e in events if e.code==0xbd3 and timeout[0].seq<e.seq<timeout[1].seq)
    check(last.args[0]-last.args[1]==1 and last.args[2]==0x800000,name)
    print(name,"final trio to watchdog/hang (s)",*(round((e.ticks-timeout[0].ticks)/19_200_000,6) for e in (watchdog,last)))
    if name=="e1cw":
        adb,early,fault = next(events[i:i+3] for i,e in enumerate(events) if e.code==0xadb)
        check(early.code==0x2fb7 and early.caller-base==0x16064 and early.args[1]==hangs[0].args[0],"early fence")
        check(fault.code==0x5ab and fault.caller-base==0x3c2c and early.ticks<fault.ticks<hangs[0].ticks,"fault")
        print("FAR",hex((fault.args[2]<<32)|fault.args[3]),"FSR",hex(fault.args[4]),"missing seq",list(range(early.seq+1,fault.seq)))
print("PASS")
