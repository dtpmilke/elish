import re
D = r"C:/elish-pc/work/tasks/gpu-invalidparam-20261111/trace/full.disasm.txt"
lines = open(D, encoding='utf-8', errors='replace').read().splitlines()
addr_re = re.compile(r'^\s*([0-9a-f]{8,12}):\s+[0-9a-f]+\s+\t(\S+)\t?(.*)$')
inst = {}
for l in lines:
    m = addr_re.match(l)
    if m: inst[int(m.group(1),16)] = (m.group(2), m.group(3).strip())

f = {a:v for a,v in inst.items() if 0x1402ac3c0 <= a <= 0x1402accb8}
print("== bl targets in 2ac3c0:")
for a,(op,ops) in sorted(f.items()):
    if op=='bl': print('  %x: bl %s' % (a, ops))
print("== epilogue region 2acbf0..2accb8:")
for a,(op,ops) in sorted(inst.items()):
    if 0x1402acbf0 <= a <= 0x1402accb8: print('  %x: %s %s' % (a,op,ops))
print("== error block 2acc40..2accc0 already above partially; print 2acc00..2accbf:")
for a,(op,ops) in sorted(inst.items()):
    if 0x1402acc00 <= a <= 0x1402acbf0: print('  %x: %s %s' % (a,op,ops))
print("== writers of +0x1130 (str ...#0x1130]) in whole disasm:")
for a,(op,ops) in sorted(inst.items()):
    if op.startswith('str') and '#0x1130]' in ops: print('  %x: %s %s' % (a,op,ops))
print("== readers of +0x1130:")
for a,(op,ops) in sorted(inst.items()):
    if op.startswith('ldr') and '#0x1130]' in ops: print('  %x: %s %s' % (a,op,ops))
print("== literal 65a001 / 0065a001 refs:")
for a,(op,ops) in sorted(inst.items()):
    if '0x65a001' in ops.lower(): print('  %x: %s %s' % (a,op,ops))
