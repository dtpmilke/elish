#!/usr/bin/env python3
# fix-bootseq.py — set bootmgr bootsequence={kd} on offline BCD copy, keep everything else
import sys, shutil, hivex

SRC = sys.argv[1]
DST = sys.argv[2]
KD  = '{69680f4d-d8d9-11f1-a795-000000005aad}'
BOOTMGR = '{9dea862c-5cdd-4e70-acc1-f32b344d4795}'

shutil.copyfile(SRC, DST)
h = hivex.Hivex(DST, write=True)

def child(node, name):
    for c in h.node_children(node):
        if h.node_name(c) == name:
            return c
    return None

objects = child(h.root(), 'Objects')
bootmgr = child(objects, BOOTMGR)
assert bootmgr is not None, 'no bootmgr'
elements = child(bootmgr, 'Elements')
assert elements is not None, 'no Elements'

n = child(elements, '24000002')
if n is None:
    n = h.node_add_child(elements, '24000002')
    t = 7  # REG_MULTI_SZ
else:
    tv = h.node_get_value(n, 'Element')
    t = h.value_type(tv)
    t = t[0] if isinstance(t, tuple) else t
if t == 1:
    data = KD.encode('utf-16-le')
elif t == 7:
    data = KD.encode('utf-16-le') + b'\x00\x00'
else:
    import uuid
    data = uuid.UUID(KD).bytes_le
h.node_set_value(n, {'key': 'Element', 't': t, 'value': data})
h.commit(DST)
print('COMMITTED bootsequence ->', KD, 'type', t)

# verify
h2 = hivex.Hivex(DST)
els = child(child(h2.root(), 'Objects'), None) if False else None
objects2 = child(h2.root(), 'Objects')
bm = child(objects2, BOOTMGR)
el2 = child(bm, 'Elements')
n2 = child(el2, '24000002')
v = h2.node_get_value(n2, 'Element')
t2, d2 = h2.value_value(v)
t2 = t2[0] if isinstance(t2, tuple) else t2
print('VERIFY 24000002 =', d2.decode('utf-16-le', 'replace').rstrip('\x00').split('\x00'), 'type', t2)
d3 = child(el2, '23000003')
v3 = h2.node_get_value(d3, 'Element')
print('VERIFY 23000003 default untouched =', h2.value_value(v3)[1].decode('utf-16-le').rstrip('\x00'))
