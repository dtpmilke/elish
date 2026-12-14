"""Bind new same-stop SMMU RAM snapshots; no device access."""
from pathlib import Path
import argparse,hashlib,json,re
from datetime import datetime,timezone
p=argparse.ArgumentParser()
for name in ['tag','kd-dir','boot-id','h-address','context-address','stop-pc']:p.add_argument('--'+name,required=True)
a=p.parse_args();assert re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9-]{0,39}',a.tag)
pc,ha,ctx=(int(x.replace('`',''),16) for x in [a.stop_pc,a.h_address,a.context_address]);base=pc-0x3bac
assert all(x>>48==0xffff for x in [pc,ha,ctx]) and not ha&7 and not ctx&7 and not base&0xfff
boot=int(a.boot_id);assert boot>0
hashes={}
for name,size in [('H',0x1c00),('gpuring',0x10000),('mmu-readback',0x18),('memstore',0xc),('faultinfo',0x50)]:
 b=(Path(a.kd_dir)/'log'/f'{a.tag}-{name}.bin').read_bytes();assert len(b)==size
 hashes[name]=hashlib.sha256(b).hexdigest()
epoch={'tag':a.tag,'BootId':boot,'StopKind':'SMMU','StopPC':hex(pc),'ModuleBase':hex(base),
       'ContextAddress':hex(ctx),'HAddress':hex(ha),'sha256':hashes,'CreatedUtc':datetime.now(timezone.utc).isoformat()}
with (Path(a.kd_dir)/'log'/f'{a.tag}-capture-epoch.json').open('x',encoding='utf-8') as f:json.dump(epoch,f,indent=2)
print('SMMU_CAPTURE_EPOCH_WRITTEN')
