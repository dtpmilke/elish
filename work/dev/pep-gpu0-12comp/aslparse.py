"""Минимальный разбор ASL-пакетов (Package {...}) для PMCL и PEP-описаний."""
import re

TOK = re.compile(
    r'"(?:\\.|[^"\\])*"|/\*.*?\*/|//[^\n]*|ToUUID\s*\(\s*"[^"]*"\s*\)'
    r'|[A-Za-z_][A-Za-z_0-9]*|0x[0-9A-Fa-f]+|\d+|[(){},*]|\S', re.S)


def toks(s):
    out = []
    for m in TOK.finditer(s):
        t = m.group(0)
        if t.startswith('/*') or t.startswith('//'):
            continue
        out.append(t)
    return out


def parse_pkg(t, i):
    assert t[i] == 'Package', t[i]
    i += 1
    if t[i] == '(':
        while t[i] != ')':
            i += 1
        i += 1
    assert t[i] == '{', t[i:i + 5]
    i += 1
    items = []
    while t[i] != '}':
        if t[i] == ',':
            i += 1
            continue
        if t[i] == 'Package':
            p, i = parse_pkg(t, i)
            items.append(p)
        else:
            items.append(t[i])
            i += 1
    return items, i + 1


def unq(x):
    return x[1:-1] if isinstance(x, str) and x.startswith('"') else x


def num(x):
    m = {'Zero': 0, 'One': 1, 'Ones': -1}
    if x in m:
        return m[x]
    if re.match(r'^(0x[0-9A-Fa-f]+|\d+)$', x):
        return int(x, 0)
    return x


def comps(pkg):
    res = []

    def walk(p):
        if isinstance(p, list):
            if p and p[0] == '"COMPONENT"':
                res.append(p)
            else:
                for q in p:
                    walk(q)
    walk(pkg)
    return res


def comp_info(c):
    d = dict(idx=num(c[1]), fstates=0, sets={}, engine={}, name=None, hw=None)
    for e in c[2:]:
        if isinstance(e, list) and e:
            h = unq(e[0])
            if h == 'FSTATE':
                d['fstates'] += 1
            elif h in ('PSTATE_SET', 'ENGINE_PSTATE_SET'):
                n = sum(1 for q in e if isinstance(q, list) and q and unq(q[0]) == 'PSTATE')
                (d['sets'] if h == 'PSTATE_SET' else d['engine'])[num(e[1])] = n
        elif isinstance(e, str) and e.startswith('"'):
            if e.startswith('"HW_BLOCK'):
                d['hw'] = unq(e)
            elif d['name'] is None:
                d['name'] = unq(e)
    return d


def load_method_pkg(path, method):
    s = open(path, encoding='utf-8', errors='replace').read()
    k = s.index('Method (%s' % method)
    t = toks(s[k:k + 6000000])
    p, _ = parse_pkg(t, t.index('Package'))
    return p
