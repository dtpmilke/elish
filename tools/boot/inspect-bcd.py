#!/usr/bin/env python3
# inspect-bcd.py — read-only dump of BCD elements (hivex)
import sys, uuid, hivex

PATH = sys.argv[1]
h = hivex.Hivex(PATH)

def child(node, name):
    for c in h.node_children(node):
        if h.node_name(c) == name:
            return c
    return None

def decode(t, data):
    if isinstance(data, int):
        return str(data)
    if t == 1:
        return data.decode('utf-16-le', 'replace').rstrip('\x00')
    if t == 7:
        return data.decode('utf-16-le', 'replace').rstrip('\x00').split('\x00')
    if t == 4 and len(data) == 4:
        return str(int.from_bytes(data, 'little'))
    if t == 3 and len(data) == 16:
        return 'GUID ' + str(uuid.UUID(bytes_le=data))
    return f'type={t} len={len(data)} hex={data[:24].hex()}'

def dump_object(objname):
    objects = child(h.root(), 'Objects')
    obj = child(objects, objname)
    if obj is None:
        print(f'[{objname}] ABSENT')
        return
    print(f'=== {objname} ===')
    desc = child(obj, 'Description')
    if desc is not None:
        els = child(desc, 'Elements')
        if els is not None:
            for e in h.node_children(els):
                v = h.node_get_value(e, 'Element')
                if v:
                    t, data = h.value_type(v), h.value_value(v)
                    t = t[0] if isinstance(t, tuple) else t
                    print(f'  {h.node_name(e)} = {decode(t, data)}')
    els = child(obj, 'Elements')
    if els is not None:
        for e in h.node_children(els):
            v = h.node_get_value(e, 'Element')
            if v:
                tv = h.value_value(v)
                if isinstance(tv, tuple):
                    t, data = tv
                else:
                    t, data = h.value_type(v), tv
                    t = t[0] if isinstance(t, tuple) else t
                print(f'  {h.node_name(e)} = {decode(t, data)}')

dump_object('{9dea862c-5cdd-4e70-acc1-f32b344d4795}')  # bootmgr
dump_object('{69680f4d-d8d9-11f1-a795-000000005aad}')   # kd entry
dump_object('{596fbf80-f006-11ee-9d5e-82c6af99b68e}')
dump_object('{596fbf81-f006-11ee-9d5e-82c6af99b68e}')
