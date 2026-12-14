"""Read-only identity capture. No GPU register or power-control access."""
import json
import subprocess
from pathlib import Path

adb=Path('C:/Users/localuser/AppData/Local/Microsoft/WinGet/Packages/Google.PlatformTools_Microsoft.Winget.Source_8wekyb3d8bbwe/platform-tools/adb.exe')
serial='ELISH_SERIAL'
def run(*args):
    return subprocess.run([str(adb),'-s',serial,*args],capture_output=True,timeout=12)
state=run('get-state')
if state.returncode or state.stdout.strip()!=b'device':
    raise SystemExit('Expected Android ELISH_SERIAL device; nothing read')
rows=[]
for path in [
    '/sys/class/kgsl/kgsl-3d0/gpu_model','/sys/kernel/gpu/gpu_model',
    '/sys/class/kgsl/kgsl-3d0/chipid',
    '/sys/devices/soc0/revision','/sys/devices/soc0/soc_id',
    '/proc/device-tree/soc/qcom,kgsl-3d0@3d00000/qcom,chipid',
]:
    p=run('exec-out','cat',path)
    row={'path':path,'returncode':p.returncode}
    if path.endswith('qcom,chipid') and p.returncode==0 and len(p.stdout)==4:
        row.update(raw_hex=p.stdout.hex(),big_endian_chipid=hex(int.from_bytes(p.stdout,'big')))
    else:
        row['output']=p.stdout.decode(errors='replace').strip()[:300]
        row['stderr']=p.stderr.decode(errors='replace').strip()[:200]
    rows.append(row)
print(json.dumps({'serial':serial,'mode':'Android read-only','reads':rows},indent=2))
