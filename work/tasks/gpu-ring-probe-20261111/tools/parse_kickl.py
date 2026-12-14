import re, sys
# parse_kickl.py <out.log> [offset] : разбор записей [KICKL] из kd-лога (non-stopping KICK-точка): R, F, кольцо от prev
path = sys.argv[1]; off = int(sys.argv[2]) if len(sys.argv) > 2 else 0
t = open(path, 'rb').read()[off:].decode('utf-8', 'ignore').replace('\r', '')
blocks = t.split('[KICKL]\n')[1:]
def dw(s):
    d = []
    for l in s.split('\n'):
        m = re.match(r'\s*(?:\d+:\s*kd>\s*)?[0-9a-f]{8}`[0-9a-f]{8}\s+((?:[0-9a-f]{8}\s*)+)$', l)
        if m: d += [int(x, 16) for x in m.group(1).split()]
    return d
def qw(s):
    q = []
    for l in s.split('\n'):
        m = re.match(r'\s*(?:\d+:\s*kd>\s*)?[0-9a-f]{8}`[0-9a-f]{8}\s+((?:[0-9a-f]{8}`[0-9a-f]{8}\s*)+)$', l)
        if m: q += [int(x.replace('`', ''), 16) for x in m.group(1).split()]
    return q
def decode(seg, base):
    out = []; i = 0
    while i < len(seg):
        w = seg[i]; k = w >> 28
        if k == 7:
            op = (w >> 16) & 0x7f; cnt = w & 0x3fff
            out.append((base + i, 'T7', op, cnt, seg[i+1:i+1+cnt])); i += 1 + cnt
        elif k == 4:
            reg = (w >> 8) & 0x3ffff; cnt = w & 0x7f
            out.append((base + i, 'T4', reg, cnt, seg[i+1:i+1+cnt])); i += 1 + cnt
        else:
            out.append((base + i, '??', w, 0, [])); i += 1
    return out
rows = []
for n, b in enumerate(blocks):
    # блок до следующего приглашения kd / эхо
    b = b.split('\nBreak')[0]
    m = re.match(r'x0=([0-9a-f]+)', b)
    body = b[m.end():] if m else b
    # R = первые 4 dw (первая строка), F = следующие 6 qw (3 строки), кольцо = остальное
    lines = body.strip('\n').split('\n')
    r = dw(lines[0]) if lines else []
    f = qw('\n'.join(lines[1:4])) if len(lines) > 3 else []
    ring = dw('\n'.join(lines[4:]))
    rows.append((n, m.group(1) if m else '?', r, f, ring))
print('KICKL blocks:', len(rows))
last_done = None
for n, h, r, f, ring in rows:
    if len(r) != 4: print(n, 'bad R', r); continue
    size, prev, wptr, gen = r
    cnt = (wptr - prev) % size
    f0 = f[0] if len(f) > 0 else None; f8 = f[1] if len(f) > 1 else None; f18 = f[3] if len(f) > 3 else None
    flag = '' if (f0 == f8) else '  <-- F+0 != F+8 (предыдущий батч НЕ завершён)'
    print(f'#{n} H={h[-6:]} R=[prev {prev:#x} wptr {wptr:#x} gen {gen:#x}] new={cnt:#x} F+0={f0:#x} F+8={f8:#x} RPTRshadow={f18:#x}{flag}' if None not in (f0, f8, f18) else f'#{n} R={r} F={f}')
if '-v' in sys.argv:
    for n, h, r, f, ring in rows:
        if len(r) != 4: continue
        size, prev, wptr, gen = r
        cnt = (wptr - prev) % size
        if cnt >= 0x60 or (len(ring) and cnt > 0x58):
            print(f'--- #{n} ring[{prev:#x}..] ({min(cnt,len(ring)):#x} dw of {cnt:#x}) ---')
        else:
            print(f'--- #{n} ring[{prev:#x}..{wptr:#x}) ---')
        for a, k, x, c, pay in decode(ring[:cnt], prev):
            print(f'  {a:04x} {k} {"op" if k=="T7" else "reg"}={x:#x} cnt={c} ' + ' '.join(f'{v:08x}' for v in pay[:6]) + (' ...' if c > 6 else ''))
