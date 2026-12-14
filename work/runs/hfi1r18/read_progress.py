"""Sample the active IB's explicit counter destinations in the already held stop."""
from pathlib import Path
import sys
import importlib.util
import json
import struct

HERE = Path(__file__).resolve().parent
spec = importlib.util.spec_from_file_location('ib_capture',HERE/'run.py')
run = importlib.util.module_from_spec(spec)
spec.loader.exec_module(run)


def read(folder, kd):
    source = folder/'ib-confirm'
    manifest = json.loads((source/'manifest.json').read_bytes())
    root = manifest['root']
    ctx = run.KD(kd,folder,False)
    cut, ring, _ = run.first_files(folder)
    check = (f'.if ((@pc==dxgmms2+0x3c3f8) & (poi(@sp+8)==0x{cut["adapter"]:x})'
             f' & (@$t11==0x{ring["engine"]:x}) & (poi(@$t11+0x13e0)==0x{root:x})'
             f' & (poi(poi(@$t11+0x1378))==0x{root:x})) {{ .echo R18_SAME_STOP }}')
    if ctx.pin[0]!=manifest['boot_id'] or 'R18_SAME_STOP' not in ctx.read(check,'progress-before'):
        raise ValueError('Different stop')
    out = folder/'progress'
    out.mkdir()
    broker = run.Broker(run.RealTransport(kd,ctx.pin[0]),out,ctx.pin[0],30)
    active = (source/'active-ib.bin').read_bytes()
    packets = run.parse_pm4(active,top=False)
    values = []
    try:
        for p in packets:
            w = p['payload']
            if p['type']!=7 or p['opcode_or_register']!=0x3e or len(w)!=3 or w[0]>>16!=0x4008:
                continue
            va = w[1] | w[2]<<32
            if va%8 or va>=1<<39:
                raise ValueError('Unaligned or out-of-range counter')
            pa = broker.translate(root,va)
            value, = struct.unpack_from('<Q',broker.page(pa&~4095),pa&4095)
            values.append(dict(word=p['word'],register=w[0],va=va,value=value))
        first = next(p for p in packets if p['type']==7 and p['opcode_or_register']==0x3f)
        lo,hi,length = first['payload']
        child = dict(va=lo|hi<<32,words=length)
        if 0<length<=1024 and 0<child['va']<(1<<39)-4*length and child['va']%4==0:
            broker.man['first_child']=broker.ib(root,child,'first-child')
            child_packets=run.parse_pm4((out/'first-child-ib.bin').read_bytes(),top=False)
            samples={}
            broker.man['child_writebacks']=run.progress_evidence(broker,root,child_packets,'first-child',samples)
            waits=[]
            for p in child_packets:
                w=p['payload']
                if p['type']==7 and p['opcode_or_register']==0x14 and len(w)==4 and w[0]==0:
                    va=w[1]|w[2]<<32
                    if 0<va<1<<39 and va%4==0:
                        pa=broker.translate(root,va)
                        value,=struct.unpack_from('<I',broker.page(pa&~4095),pa&4095)
                        waits.append(dict(word=p['word'],va=va,reference=w[3],sample=value))
            broker.man['child_waits']=waits
    finally:
        broker.man['reg_to_mem']=values
        (out/'progress.json').write_text(json.dumps(broker.man,indent=2),encoding='utf-8')


if __name__=='__main__':
    import argparse
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument('--out',type=Path,required=True)
    cli.add_argument('--live',required=True,action='store_true')
    read(cli.parse_args().out.resolve(),Path('C:/kd'))
