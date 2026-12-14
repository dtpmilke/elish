"""Bind newly captured files to an acknowledged first-HANG stop. No target I/O."""
from pathlib import Path
import argparse
import hashlib
import json
import re
from datetime import datetime,timezone

p=argparse.ArgumentParser()
p.add_argument('--tag',required=True)
p.add_argument('--kd-dir',type=Path,required=True)
p.add_argument('--boot-id',type=int,required=True)
p.add_argument('--h-address',required=True)
p.add_argument('--stop-pc',required=True)
a=p.parse_args()
assert re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9-]{0,39}',a.tag)
addr=lambda x:int(x.replace('`',''),16)
pc,ha=addr(a.stop_pc),addr(a.h_address)
base=pc-0x1b798
assert pc>>48==0xffff and ha>>48==0xffff and not ha&7 and not base&0xfff
assert a.boot_id>0
hashes={}
for n in ['H','gpuring','mmu-readback']:
    f=a.kd_dir/'log'/f'{a.tag}-{n}.bin'
    if f.exists():hashes[n]=hashlib.sha256(f.read_bytes()).hexdigest()
assert 'H' in hashes
epoch={'StopKind':'HANG','tag':a.tag,'BootId':a.boot_id,'HAddress':hex(ha),'ModuleBase':hex(base),
       'StopPC':hex(pc),'sha256':hashes,'CreatedUtc':datetime.now(timezone.utc).isoformat()}
with (a.kd_dir/'log'/f'{a.tag}-capture-epoch.json').open('x',encoding='utf-8') as f:
    json.dump(epoch,f,indent=2)
print('CAPTURE_EPOCH_WRITTEN')
