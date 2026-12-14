"""Capture at the separately identified STEP_AT_RETURN; keep hardware lifecycle intact."""
import json,sys
from pathlib import Path
R=Path(__file__).resolve().parent
T=R.parents[1]/'tasks/gmu-fwt1-20261117'
sys.path[:0]=[str(T/'hfi-kd-adapter'),str(T/'hfi1-capture')]
from host_adapter import Pins,RealKdAdapter
from transport import RealTransport
from capture import capture
import psutil
def read(name): return json.loads((R/name).read_text(encoding='utf-8-sig'))
pins=Pins(**read('runtime.json'))
record=read('diagnostic/ownership.json')
import subprocess as sp,re
ctx='.printf "R8 pc=%p lr=%p thread=%p proc=%p w23=%x\\n", @pc, @lr, @$thread, @$proc, @w23'
p=sp.run(['powershell.exe','-NoProfile','-ExecutionPolicy','Bypass','-File',str(T.parents[2]/'tools/kd-v3/kd-send.ps1'),'-Command',ctx],capture_output=True)
(R/'capture-step-context.json').write_bytes(p.stdout)
p.check_returncode()
step=read('capture-step-context.json')
logger=read('diagnostic/control/trace-01.json')
assert record['state']=='cleared' and record['owner'] in [bp['owner'] for bp in logger['breakpoints'] if bp['id']==17]
pc=pins.module_base+0x2bec5c
cpu=int(step['Output'].strip().split(':')[0])
assert step['Output'].strip()==f"{cpu}: kd> R8 pc={pc:x} lr={pc:x} thread={logger['thread']:x} proc={logger['process']:x} w23=102"
adapter=RealKdAdapter(pins,R/'capture-transport',execute=True)
probe=adapter._probe()
assert step['BootId']==pins.boot_id and step['Ack']==f"__KD_ACK_{step['RequestId']}_END__" and probe['LogPos']==step['LogPosEnd']
adapter._confirmed(step,{'LogPos':step['LogPos']},probe)
anchor=dict(boot_id=pins.boot_id,session=pins.session,module_base=pins.module_base,module_incarnation=record['identity']['module_incarnation'],owner=record['owner'],break_since=probe['Status']['Raw']['BreakSinceUtc'],cursor=probe['LogPos'],origin='STEP_AT_RETURN',cpu=cpu,thread=logger['thread'],id17_status='CLEARED')
kdout=Path(psutil.Process(pins.kd_pid).cwd())
result=capture(RealTransport(adapter,anchor,kdout),anchor,kdout,R/'capture')
print(json.dumps(result,indent=2))
sys.exit(0 if result['status']=='COMPLETE' else 2)
