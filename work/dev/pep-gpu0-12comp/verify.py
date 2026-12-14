"""Сверка PEP-описания (SSDT_pep12b.asl: H0MD + H1MD) с GPU0.PMCL по индексу компонента.
PASS/FAIL по: числу PSTATE_SET, числу PSTATE в каждом наборе (ENGINE_PSTATE_SET не считаются), числу FSTATE (доп.)."""
import os, sys
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from aslparse import load_method_pkg, comps, comp_info

LIVE = 'C:/elish-pc/work/tasks/gpu-pmlc-20261112/live.dsl'
SSDT = os.path.join(HERE, 'SSDT_pep12b.asl')

pm = {i['idx']: i for i in (comp_info(c) for c in comps(load_method_pkg(LIVE, 'PMCL')))}
pep = {}
dup = []
for m in ('H0MD', 'H1MD'):
    for c in comps(load_method_pkg(SSDT, m)):
        i = comp_info(c)
        i['src'] = m
        if i['idx'] in pep:
            dup.append(i['idx'])
        pep[i['idx']] = i

bad = 0
for idx in range(12):
    d, p = pm[idx], pep.get(idx)
    if p is None:
        print('comp %2d FAIL: нет в PEP' % idx)
        bad += 1
        continue
    errs = []
    if len(d['sets']) != len(p['sets']):
        errs.append('SetCount pmcl=%d pep=%d' % (len(d['sets']), len(p['sets'])))
    for si, n in sorted(d['sets'].items()):
        pn = p['sets'].get(si)
        if pn != n:
            errs.append('set%d PSTATE pmcl=%d pep=%s' % (si, n, pn))
    if d['fstates'] != p['fstates']:
        errs.append('FSTATE pmcl=%d pep=%d' % (d['fstates'], p['fstates']))
    if errs:
        bad += 1
    print('comp %2d %-4s %s  sets=%d  %s' % (idx, p['src'], 'FAIL' if errs else 'PASS', len(p['sets']), '; '.join(errs)))
if dup:
    print('FAIL: дубликаты индексов', dup)
    bad += 1
print('ИТОГ:', 'PASS' if not bad else 'FAIL (%d)' % bad)
sys.exit(1 if bad else 0)
