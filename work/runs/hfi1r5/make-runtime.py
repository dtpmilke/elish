from pathlib import Path
import sys,json,hashlib,re
ROOT=Path('C:/elish-pc')
PKG=ROOT/'work/tasks/gmu-fwt1-20261117/hfi-kd-adapter'
RUN=ROOT/'work/runs/hfi1r5'
sys.path.insert(0,str(PKG))
from host_adapter import Pins,RealKdAdapter
p=json.loads((RUN/'runtime-probe.json').read_text(encoding='utf-8-sig'))
s=p['Status']; raw=s['Raw']
assert s['EffectiveState']=='break' and not p['Pending']
log=Path('C:/kd/out.log').read_bytes()[int(json.loads((RUN/'entry-go.json').read_text(encoding='utf-8-sig'))['LogPos'].split(':')[1]):].decode(errors='replace')
# Marker is from this fresh run, and module base is derived from the verified entry PC.
m=re.findall(r'\[HFI-ENTRY-STOP\]\s*\n\s*pc=([0-9a-fA-F`]+)',log)
assert len(m)==1,m
pc=int(m[0].replace('`',''),16); base=pc-0x1335f0
engine=next(x for x in p['Modules'] if x['Name'].lower()=='dbgeng.dll')
def sha(path):return hashlib.sha256(Path(path).read_bytes()).hexdigest()
tools=ROOT/'tools/kd-v3'; ext=PKG/'native/page-aware/hfi_bridge.dll'
assert sha(ext)=='0eb22f6fae79707fa561ebd156bb46246214a9d6391354cc8db578d58b195a36'
d=dict(kd_dir='C:/kd',tools_dir=str(tools),extension_path=str(ext),extension_sha256=sha(ext),driver_path=str(ROOT/'work/dev/signed/qcdxkm8250-s4a-p1x.sys'),session=f"{s['WrapperPid']}:{raw['WrapperStartTicks']}:{s['KdPid']}:{p['KdStartTicks']}",boot_id=s['BootId'],wrapper_pid=s['WrapperPid'],wrapper_start_ticks=raw['WrapperStartTicks'],kd_pid=s['KdPid'],kd_start_ticks=p['KdStartTicks'],host_boot_ticks=p['HostBootTicks'],kernel_base=raw['KernelBase'],module_base=base,engine_identity='dbgeng:'+engine['Version'].split(' ')[0],engine_sha256=engine['Sha256'],engine_path=engine['Path'],sender_sha256=sha(tools/'kd-send.ps1'),library_sha256=sha(tools/'kdv3-lib.ps1'),break_sha256=sha(tools/'kd-break.ps1'),probe_sha256=sha(PKG/'runtime_probe.ps1'))
Pins(**d).validate()
with (RUN/'runtime.json').open('x') as f:json.dump(d,f,indent=2)
print('ENTRY_PC',hex(pc),'BASE',hex(base))



