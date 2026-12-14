# pkgdump.py <file.dsl> <MethodName> [startline]: compact dump of PEP Package description (S-expr)
import sys, re
BS = chr(92)
path = sys.argv[1]; meth = sys.argv[2]; start = int(sys.argv[3]) if len(sys.argv) > 3 else 0
txt = open(path, encoding='latin1').read().split('\n')
idx = None
for i, l in enumerate(txt):
    if i >= start and re.search('Method [(]%s,' % re.escape(meth), l):
        idx = i; break
if idx is None:
    sys.exit('no method')
body = '\n'.join(txt[idx:idx + 20000])
q = chr(34)
pat = (q + '(?:[^' + q + BS + BS + ']|' + BS + BS + '.)*' + q + '|0x[0-9A-Fa-f]+|[A-Za-z_][A-Za-z0-9_.' + BS + BS + ']*|[{}(),]')
tok = re.findall(pat, body)
pos = 0
while pos < len(tok) and tok[pos] != 'Package':
    pos += 1

def parse(p):
    assert tok[p] == 'Package'
    p += 1
    assert tok[p] == '('; p += 1
    while tok[p] != ')':
        p += 1
    p += 1
    assert tok[p] == '{', tok[p - 3:p + 3]; p += 1
    items = []
    while tok[p] != '}':
        t = tok[p]
        if t == 'Package':
            it, p = parse(p); items.append(it)
        elif t == ',':
            p += 1
        else:
            if t == 'Zero': t = '0'
            elif t == 'One': t = '1'
            items.append(t); p += 1
    return items, p + 1

tree, _ = parse(pos)

def flat(x):
    if isinstance(x, str):
        return x
    return '[' + ' '.join(flat(i) for i in x) + ']'

MAXD = int(sys.argv[4]) if len(sys.argv) > 4 else 4
def show(x, d=0):
    if isinstance(x, str):
        print('  ' * d + x); return
    if d >= MAXD or all(isinstance(i, str) for i in x):
        print('  ' * d + flat(x)); return
    strs = [i for i in x if isinstance(i, str)]
    print('  ' * d + '[' + ' '.join(strs) + ']')
    for i in x:
        if not isinstance(i, str):
            show(i, d + 1)
show(tree)
