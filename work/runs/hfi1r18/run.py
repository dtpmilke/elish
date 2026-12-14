"""Capture the active top-level IB before allowing the first TDR to continue."""
import argparse
import hashlib
import importlib.util
import json
from pathlib import Path
import re
import struct
import sys
import time

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent/'hfi1r17'))
spec = importlib.util.spec_from_file_location('r17_observer', HERE.parent/'hfi1r17/observe.py')
r17_observer = importlib.util.module_from_spec(spec)
spec.loader.exec_module(r17_observer)
from follow import KD, first_files

sys.path.insert(0, str(HERE.parents[1]/'tasks/gmu-fwt1-20261117/buffer-review/HANG8'))
from capture_ib_ram import Abort, Broker, RealTransport
from depth1 import parse_pm4
from ring_selector import select


def progress_evidence(reader, root, packets, label, page_samples):
    rows = []
    for packet in packets:
        op, payload = packet['opcode_or_register'], packet['payload']
        if packet['type'] != 7:
            continue
        if op == 0x46 and len(payload) == 4 and (payload[0] & 0xff) in (0x1c,0x1d,4):
            addr = payload[1] | payload[2]<<32
        elif op == 0x3d and len(payload) == 3:
            addr = payload[0] | payload[1]<<32
        else:
            continue
        if not 0 < addr < (1<<39) or addr & 3:
            continue
        if addr not in page_samples:
            if len({a>>12 for a in page_samples} | {addr>>12}) > 3:
                continue
            pa = reader.translate(root,addr)
            page = reader.page(pa & ~4095)
            page_samples[addr] = struct.unpack_from('<I',page,pa&4095)[0]
        rows.append(dict(buffer=label,word=packet['word'],opcode=op,address=hex(addr),
                         expected=payload[-1],sample=page_samples[addr]))
    return rows


def capture(folder, kd, identity, cp):
    cut, ring, _ = first_files(folder)
    progress = cp['before']
    if (not cp['samples_agree'] or progress['completed'] != cut['completed'] or
            not cut['completed'] < progress['started'] <= cut['submitted']):
        raise ValueError('CPU and GPU observations do not identify a stable, outstanding fence')
    debugger = KD(kd, folder, False)
    if debugger.pin != identity:
        raise ValueError('KD boot changed')
    h = ring['engine']
    guard = (f'(@pc==dxgmms2+0x3c3f8) & (@$t11==0x{h:x}) & '
             f'(poi(@sp+8)==0x{cut["adapter"]:x}) & ($vvalid(@$t11,0x1b60)!=0) & '
             '($vvalid(poi(@$t11+0x1378),0x18)!=0)')
    report = ('.printf "R18_ROOT %p %p %p %p %x\\n",poi(@$t11+0x13e0),'
              'poi(poi(@$t11+0x1378)),poi(@$t11+0x1370),'
              'poi(@$t11+0x1b38)-qcdxkm8250,dwo(poi(@$t11+0x1378)+0x10)')
    cmd = '.if ('+guard+') { '+report+' }'
    def roots(label):
        until = time.monotonic()+5
        while time.monotonic()<until:
            current = r17_observer.state(kd)
            if not current['HeldRequest']:
                break
            time.sleep(.15)
        output = debugger.read(cmd,label,15)
        matches = re.findall(r'(?:^|kd>\s*)R18_ROOT ((?:[a-fA-F0-9`]+ ){4}[a-fA-F0-9]+)\s*$',output,re.M)
        if len(matches) != 1:
            raise ValueError('Unable to bind the live SMMU context to this stop')
        return tuple(int(v.replace('`',''),16) for v in matches[0].split())
    context = roots('root-before')
    requested, latched, gpu_readback, layout, control = context
    register = {0x19e568:0x4002a008, 0x19e428:0x40012008}[layout]
    chosen = select((folder/'cp-ring.bin').read_bytes(),progress['started'],progress['completed'],
                    gpu_readback,register)
    root = chosen['root']
    if requested != root or latched != root or control & 63 != 25 or (control>>14) & 3:
        raise ValueError('Ring and current hardware readback disagree on translation')
    output = folder/'ib'
    if output.exists():
        output = folder/'ib-confirm'
    output.mkdir(exist_ok=False)
    reader = Broker(RealTransport(kd,identity[0]),output,identity[0],30)
    ib, = chosen['active']['ib']
    reader.man.update(fence=progress['started'],previous=progress['completed'],root=root,
                      root_fence=chosen['root_batch']['fence'],cp=cp)
    try:
        reader.man['active_ib'] = reader.ib(root,ib,'active')
        data = (output/'active-ib.bin').read_bytes()
        if len(data)!=4*ib['words'] or hashlib.sha256(data).hexdigest()!=reader.man['active_ib']['sha256']:
            raise ValueError('Incomplete IB')
        # Verify the same root and stop after physical reads. Each read has a separate KD receipt.
        debugger = KD(kd, folder, False)
        if debugger.pin != identity or roots('root-after') != context:
            raise ValueError('Stop or root changed during capture')
        packets = parse_pm4(data,top=False)
        (output/'packets.json').write_text(json.dumps(packets,indent=2),encoding='utf-8')
        reader.man['packet_count']=len(packets)
        reader.deadline = time.monotonic()+30
        samples = {}
        reader.man['progress_writes'] = []
        try:
            reader.man['progress_writes'].extend(progress_evidence(reader,root,packets,'active',samples))
            reader.capture_depth1(root,ib)
            for child in reader.man['depth1']['children']:
                if child.get('data_complete'):
                    child_packets = parse_pm4((output/child['file']).read_bytes(),top=False)
                    reader.man['progress_writes'].extend(progress_evidence(reader,root,child_packets,child['file'],samples))
        except Abort as exc:
            reader.man['optional_read_limit'] = str(exc)
        debugger = KD(kd, folder, False)
        if debugger.pin != identity or roots('root-final') != context:
            raise ValueError('Stop or root changed during the supplementary reads')
        reader.man['status']='captured'
    finally:
        (output/'manifest.json').write_text(json.dumps(reader.man,indent=2),encoding='utf-8')


if __name__ == '__main__':
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument('--live',action='store_true',required=True)
    cli.add_argument('--out',type=Path,required=True)
    cli.add_argument('--hold-after-ib',action='store_true')
    args = cli.parse_args()
    r17_observer.observe(args.out.resolve(),Path('C:/kd'),capture,args.hold_after_ib)
