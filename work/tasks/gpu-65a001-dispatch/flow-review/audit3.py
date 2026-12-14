import re
D = r"C:/elish-pc/work/tasks/gpu-invalidparam-20261111/trace/full.disasm.txt"
addr_re = re.compile(r'^\s*([0-9a-f]{8,12}):\s+[0-9a-f]+\s+\t(\S+)\t?(.*)$')
inst = {}
for l in open(D, encoding='utf-8', errors='replace'):
    m = addr_re.match(l)
    if m: inst[int(m.group(1),16)] = (m.group(2), m.group(3).strip())
def dump(lo,hi,tag):
    print("== %s %x..%x" % (tag,lo,hi))
    for a,(op,ops) in sorted(inst.items()):
        if lo<=a<=hi: print('  %x: %s %s' % (a,op,ops))
dump(0x1402bafc8,0x1402bb0c0,'writer 2bafc8 (table select, reads [x19+0x1130])')
dump(0x1402b5590,0x1402b5600,'writer region 2b55b4')
dump(0x1402b5650,0x1402b5740,'writer region 2b5684..2b572c')
dump(0x1402aee20,0x1402aee60,'writer 2aee44')
