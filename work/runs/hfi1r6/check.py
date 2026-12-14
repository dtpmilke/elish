from pathlib import Path
import json, re, subprocess, sys
r = Path(__file__).resolve().parent
def load(name):
    return json.loads((r/name).read_text(encoding='utf-8-sig'))
def kd(name, *args):
    cmd = ['powershell.exe','-NoProfile','-ExecutionPolicy','Bypass','-File','C:/elish-pc/tools/kd-v3/kd-send.ps1',*args]
    proc = subprocess.run(cmd,capture_output=True,timeout=60)
    (r/name).write_bytes(proc.stdout)
    proc.check_returncode()
    result=json.loads(proc.stdout.decode('utf-8-sig'))
    if isinstance(result,list):
        result, = result
    assert result['Consumed'] and result['State']=='acknowledged' and result['TargetState']=='break'
    return result['Output']
outcome=load('control-result.json')
if outcome['status']=='HIT_CAPTURE_REQUIRED':
    subprocess.run([sys.executable,str(r/'verify.py')],check=True)
else:
    s=kd('l0-pointer.json','-Command','bl; lm m qcdxkm8250; dq qcdxkm8250+0x1c6b80 L1')
    matches=re.findall(r'(?im)^\s*([a-f0-9]{8}`[a-f0-9]{8})\s+([a-f0-9]{8}`[a-f0-9]{8})\s*$',s)
    addr,ptr=matches[-1]
    assert int(addr.replace('`',''),16)==load('runtime.json')['module_base']+0x1c6b80
    pointer=hex(int(ptr.replace('`',''),16))
    assert int(pointer,16)>0
    dest=r/'hfi1r6-l0.bin'
    assert not dest.exists()
    script=r/'l0.kd'
    script.write_text(f'.if ((poi(qcdxkm8250+0x1c6b80) == {pointer}) & ($vvalid({pointer},0x2800))) {{ .writemem "{dest.as_posix()}" {pointer} L?0x2800 }} .else {{ .echo L0_UNAVAILABLE }}\n')
    output=kd('l0-receipt.json','-CommandFile',str(script),'-AllowDanger')
    assert 'Writing 2800 bytes' in output
    subprocess.run([sys.executable,str(r/'decode.py')],check=True)
    print(outcome,flush=True)
(r/'kd-before-return.log').write_bytes(Path('C:/kd/out.log').read_bytes())


