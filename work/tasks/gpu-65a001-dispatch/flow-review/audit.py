import re, sys
D = r"C:/elish-pc/work/tasks/gpu-invalidparam-20261111/trace/full.disasm.txt"
lines = open(D, encoding='utf-8', errors='replace').read().splitlines()
# lines look like:  1402ac3f4: cbz x21, ...
addr_re = re.compile(r'^\s*([0-9a-f]{8,12}):\s+[0-9a-f]+\s+\t(\S+)\t?(.*)$')
inst = {}
for l in lines:
    m = addr_re.match(l)
    if m:
        inst[int(m.group(1), 16)] = (m.group(2), m.group(3) or '')

def fn(lo, hi): return {a: v for a, v in inst.items() if lo <= a <= hi}

f = fn(0x1402ac3c0, 0x1402accb8)
print("== 2ac3c0 body: %d instrs, range %x..%x" % (len(f), min(f), max(f)))
blr = [(a, ops) for a, (op, ops) in sorted(f.items()) if op == 'blr']
print("== BLR count:", len(blr))
for a, ops in blr:
    # context: 4 instrs before
    prevs = [x for x in sorted(f) if x < a][-4:]
    ctx = ' | '.join('%x:%s %s' % (p, f[p][0], f[p][1]) for p in prevs)
    print('blr @%x %s   << %s' % (a, ops, ctx))
# all rets
rets = [(a, ops) for a, (op, ops) in sorted(f.items()) if op == 'ret']
print("== RET count:", len(rets), [hex(a) for a, _ in rets])
# branches out of function (targets beyond range)
br_out = []
for a, (op, ops) in sorted(f.items()):
    if op in ('b', 'b.ne', 'b.eq', 'b.hs', 'b.lo', 'b.ge', 'b.lt', 'b.mi', 'b.pl', 'b.hi', 'b.ls', 'b.gt', 'b.le', 'cbz', 'cbnz', 'tbz', 'tbnz'):
        m = re.findall(r'#0x([0-9a-f]+)', ops)
        for t in m:
            tv = int(t, 16)
            if not (0x1402ac3c0 <= tv <= 0x1402accb8):
                br_out.append((a, op, ops))
print("== branches out of func:", len(br_out))
for a, op, ops in br_out: print('  %x: %s %s' % (a, op, ops))
