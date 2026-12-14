#!/usr/bin/env python3
# svc-start.py <hive>... — Start/ImagePath elish*/USB-сервисов в ControlSet001 (hivex, только чтение)
import sys, hivex
names = ['elishusb','elishlink','elishbl','elishnt','elishipcc','elishbat','elishtsens','elishsleepst','elishpcie','elishgpu','elishwav','QCDX','UFX01000','UrsCx01000','UrsSynopsys','UcmUcsiCx0101','qcusbfnssfilter8250']
for p in sys.argv[1:]:
    h = hivex.Hivex(p); r = h.root()
    def ch(n, name):
        for c in h.node_children(n):
            if h.node_name(c).lower() == name.lower(): return c
    sel = ch(r,'Select'); cur = 1
    if sel:
        for v in h.node_values(sel):
            if h.value_key(v) == 'Current': cur = h.value_dword(v)
    svc = ch(ch(r,'ControlSet%03d' % cur),'Services')
    print('==', p.split('/')[-1], 'ControlSet%03d' % cur)
    for n in names:
        s = ch(svc, n)
        if not s: print('  %-22s (нет)' % n); continue
        d = {h.value_key(v): v for v in h.node_values(s)}
        st = h.value_dword(d['Start']) if 'Start' in d else None
        print('  %-22s Start=%s' % (n, st))
