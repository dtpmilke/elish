import collections, sys
rows = [l.rstrip('\n').split('|') for l in open('error-devices.txt', encoding='utf-8', errors='replace') if l.strip()]
print(len(rows), 'devices')
c = collections.Counter()
ex = {}
for r in rows:
    if len(r) < 8:
        continue
    iid, cls, name, pc, ps, hw, svc, inf = r[:8]
    key = (iid.split(chr(92))[0], hw.split(';')[0][:48], pc, ps, svc, inf)
    c[key] += 1
    ex.setdefault(key, (name, iid))
for k, v in c.most_common():
    print(v, k, '|', ex[k][0], '|', ex[k][1][:70])
