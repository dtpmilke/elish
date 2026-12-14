"""Inventory writes and waits in each explicitly referenced first-level IB."""
import argparse
import json
import struct
import time
from pathlib import Path
from read_progress import run


def collect(folder, source=None):
    source=source if source is not None else folder/'ib-confirm'
    man=json.loads((source/'manifest.json').read_bytes())
    if man['status']!='captured':
        raise ValueError('Unconfirmed top-level IB')
    kd=Path('C:/kd')
    debugger=run.KD(kd,folder,False)
    cut, engine, _=run.first_files(folder)
    check=(f'.if ((@pc==dxgmms2+0x3c3f8) & (poi(@sp+8)==0x{cut["adapter"]:x}) & '
           f'(@$t11==0x{engine["engine"]:x}) & (poi(@$t11+0x13e0)==0x{man["root"]:x}) & '
           f'(poi(poi(@$t11+0x1378))==0x{man["root"]:x})) {{ .echo R18_CHILD_STOP }}')
    if debugger.pin[0]!=man['boot_id'] or 'R18_CHILD_STOP' not in debugger.read(check,'children-before'):
        raise ValueError('Different stop')
    parent=run.parse_pm4((source/'active-ib.bin').read_bytes(),top=False)
    calls={}
    for p in parent:
        if p['type']==7 and p['opcode_or_register']==0x3f:
            lo,hi,n=p['payload']
            va=lo|hi<<32
            if not (va%4==0 and 0<va<(1<<39)-4*n and 0<n<=1024):
                raise ValueError('Invalid IB range')
            calls.setdefault((va,n),[]).append(p['word'])
    base=folder/'children'
    base.mkdir()
    report=[]
    for idx,((va,n),sites) in enumerate(calls.items()):
        if idx%6==0:
            group=base/str(idx)
            group.mkdir()
            reader=run.Broker(run.RealTransport(kd,man['boot_id']),group,man['boot_id'],30)
        reader.deadline=time.monotonic()+30
        label=f'child-{idx:02}'
        info=reader.ib(man['root'],dict(va=va,words=n),label)
        packets=run.parse_pm4((group/(label+'-ib.bin')).read_bytes(),top=False)
        markers=[]
        for p in packets:
            w=p['payload']
            if p['type']==7 and p['opcode_or_register'] in (0x46,0x14) and len(w)==4:
                markers.append(dict(word=p['word'],op=p['opcode_or_register'],code=w[0],
                                    address=w[1]|w[2]<<32,value=w[3]))
        report.append(dict(**info,sites=sites,markers=markers))
        (base/'markers.json').write_text(json.dumps(report,indent=2),encoding='utf-8')
        (group/'manifest.json').write_text(json.dumps(reader.man,indent=2),encoding='utf-8')
    final_check = run.KD(kd, folder, False)
    if final_check.pin != debugger.pin or 'R18_CHILD_STOP' not in final_check.read(check,'children-after'):
        raise ValueError('Stop changed during child capture')


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--out',type=Path,required=True)
    parser.add_argument('--live',action='store_true',required=True)
    collect(parser.parse_args().out.resolve())
