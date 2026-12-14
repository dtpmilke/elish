from pathlib import Path
import json,re,sys,subprocess as sp,time
R=Path(__file__).resolve().parent
def read(n):return json.loads((R/n).read_text(encoding='utf-8-sig'))
pins=read('runtime.json')
obs=read('diagnostic/control/trace-01.json')
base=pins['module_base']
target=base+0x2bec5c
owner=read('diagnostic/ownership.json')['owner']
def kd(name,*args,go=False):
 p=sp.run(['powershell.exe','-NoProfile','-ExecutionPolicy','Bypass','-File','C:/elish-pc/tools/kd-v3/kd-send.ps1',*args],capture_output=True,timeout=35)
 (R/(name+'.json')).write_bytes(p.stdout)
 j=read(name+'.json')
 assert j['BootId']==pins['boot_id'] and j['Consumed'] and p.returncode==(3 if go else 0),j
 print(name,j['Output'],flush=True)
 return j
ctx=r'.printf "R8 pc=%p lr=%p thread=%p proc=%p w23=%x savedlr=%p\n", @pc, @lr, @$thread, @$proc, @w23, poi(@sp+8)'
outcome=read('control-result.json')
assert outcome['cleanup17']==outcome['cleanup18']=='CLEARED'
armed=True
for i in range(1,8):
 j=kd(f'recovery-ctx-{i}','-Command',ctx)
 m=re.search(r'R8 pc=(\w+) lr=(\w+) thread=(\w+) proc=(\w+) w23=(\w+) savedlr=(\w+)',j['Output'])
 pc,lr,thread,proc,w23,saved=map(lambda x:int(x,16),m.groups())
 original=(thread,proc,w23)==(obs['thread'],obs['process'],0x102)
 if original and pc==target and lr==target:
  sp.run([sys.executable,str(R/'capture-step.py')],check=True)
  verified=sp.run([sys.executable,str(R/'verify.py')],capture_output=True,check=True)
  (R/'verified.json').write_bytes(verified.stdout)
  break
 if original and (pc==base+0x10958 and lr==target or pc==base+0x10954 and saved==target):
  kd(f'recovery-step-{i}','-Command','t')
  continue
 if not armed:
  bl=kd('recovery-inventory','-Command','bl')['Output']
  assert not re.search(r'\b19\s+[ed]\b',bl)
  cmd=f'bp19 /1 /t 0x{obs["thread"]:x} 0x{base+0x10958:x} ".echo [R8-RET:{owner}]; r pc"'
  kd('recovery-ret-arm','-Command',cmd)
  bl=kd('recovery-ret-check','-Command','bl')['Output']
  assert f'[R8-RET:{owner}]' in bl and f'{base+0x10958:016x}' in bl.replace('`','')
  armed=True
 start=kd(f'recovery-go-{i}','-Continue',go=True)['LogPosEnd']
 until=time.monotonic()+25
 while time.monotonic()<until:
  state=json.loads(Path('C:/kd/status.json').read_text(encoding='utf-8-sig'))
  assert state['BootId']==pins['boot_id'] and state['KdPid']==pins['kd_pid']
  if state['State']=='break' and Path('C:/kd/out.log').stat().st_size>int(start.split(':')[1]):break
  time.sleep(.25)
 else:raise TimeoutError('return breakpoint wait')
else:raise RuntimeError('step limit')

