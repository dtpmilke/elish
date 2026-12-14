"""Recheck the signed image, historical r9 receipts, replay and r10 regression suite offline."""
from hashlib import sha256
import json
import re
import unittest
import pefile

from analyze import replay_r9
from launch import event_slot_addresses
from observe import check_receipt, load
from plan import DIGEST, HERE, IMAGE, Point, make_points, module_base
from prepare_package import PACKAGE, R9_SHA256
from verify_retry import verify as verify_retry

ARCHIVE=HERE.parent/'hfi1r9/live'

def receipt(name):
    obj=load(ARCHIVE/name)
    return check_receipt(obj,0,load(ARCHIVE/'identity.json')['boot_id'])['Output']

def memory(name):
    words={}
    for addr,cols in re.findall(r'([0-9a-f]{8}`[0-9a-f]{8})  ((?:[0-9a-f]{8}`[0-9a-f]{8} *)+)',receipt(name)):
        start=int(addr.replace('`',''),16)
        for i,word in enumerate(cols.split()):
            words[start+8*i]=int(word.replace('`',''),16)
    return words

def main():
    def unique(pattern):
        result,=ARCHIVE.glob(pattern)
        return result.name
    r9=(ARCHIVE.parent/'candidate/qcdxkm8250.signed.sys').read_bytes()
    if sha256(r9).hexdigest()!=R9_SHA256:
        raise ValueError('archived r9 image mismatch')
    pe_r9=pefile.PE(data=r9,fast_load=True)
    base=module_base(receipt('entry-9d23b363.json'),receipt(next(ARCHIVE.glob('module-*.json')).name),pe_r9)
    gate,ps=make_points(base,'10'*16)
    retry = verify_retry(IMAGE)
    manifest = load(PACKAGE.parent/'manifest.json')
    if manifest['source_sha256']!=R9_SHA256 or manifest['driver_sha256']!=DIGEST:
        raise ValueError('switch package manifest image mismatch')
    if (PACKAGE/'qcdxkm8250.r9.sys').read_bytes()!=r9 or (PACKAGE/'qcdxkm8250.signed.sys').read_bytes()!=IMAGE.read_bytes():
        raise ValueError('switch package driver mismatch')
    for name, expected in manifest['files'].items():
        if sha256((PACKAGE/name).read_bytes()).hexdigest()!=expected:
            raise ValueError(f'switch package file mismatch: {name}')
    cpu=receipt(unique('worker-regs-1058f8-*.json'))
    handle=int(re.search(r'\bx21=([a-f0-9]+)',cpu)[1],16)
    table=memory(unique('worker-controllers-*.json'))
    ctx=table[base+0x21e380+8*((handle>>8)&255)]
    table_va,slot=event_slot_addresses(base,handle,ctx)
    obj=memory(unique('worker-controller-1-*.json'))[slot]
    stack=receipt(unique('worker-stack-*.json'))
    if not re.search(fr'\b{obj:x}\s+SynchronizationEvent',stack):
        raise AssertionError('dynamic waiter object mismatch')
    inventory=receipt('dsi-armed-87e6477a.json')
    old=Point(21,base+0x100c14,'.printf "D91e5ece-ENABLE port=%x raw=%x classes=%x", @w20,@w11,@w13; .echo; gc')
    if not old.matches(inventory) or any(p.matches(inventory) for p in ps):
        raise AssertionError('incorrect breakpoint ownership match')
    suites=unittest.defaultTestLoader.discover(str(HERE),pattern='test_*.py')
    suite=unittest.TextTestRunner(verbosity=1).run(suites)
    if not suite.wasSuccessful():
        raise SystemExit(1)
    replay=replay_r9(ARCHIVE)
    result=dict(scope='offline',image_sha256=DIGEST,archive_image_sha256=R9_SHA256,retry_replay=retry,gate_rva=hex(gate.address-base),
                trace_sites=len(ps),tests=suite.testsRun,archived_live_waiter=dict(handle=hex(handle),
                table=hex(table_va),context=hex(ctx),slot=hex(slot),event=hex(obj)),
                r9=replay, log_sha256={name:sha256((ARCHIVE/name).read_bytes()).hexdigest() for name in replay})
    (HERE/'local-verification.json').write_text(json.dumps(result,indent=2)+'\n',encoding='utf-8')
    print(json.dumps(result,indent=2))

if __name__=='__main__':
    main()
