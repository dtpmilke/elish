"""Read exported KGSL power-level policy in Android; no writes or MMIO."""
from pathlib import Path
from datetime import datetime,timezone
import json,subprocess
adb=Path('C:/Users/localuser/AppData/Local/Microsoft/WinGet/Packages/Google.PlatformTools_Microsoft.Winget.Source_8wekyb3d8bbwe/platform-tools/adb.exe')
serial='ELISH_SERIAL'
def run(*args):return subprocess.run([str(adb),'-s',serial,*args],capture_output=True,timeout=12)
s=run('get-state')
assert s.returncode==0 and s.stdout.strip()==b'device','Expected Android serial ELISH_SERIAL'
rows=[]
for name in ['gpu_model','gpu_available_frequencies','freq_table_mhz','num_pwrlevels',
             'max_gpuclk','gpuclk','min_pwrlevel','max_pwrlevel','default_pwrlevel','thermal_pwrlevel']:
 path='/sys/class/kgsl/kgsl-3d0/'+name
 p=run('exec-out','cat',path)
 rows.append({'path':path,'returncode':p.returncode,'output':p.stdout.decode(errors='replace').strip()[:1000],
              'stderr':p.stderr.decode(errors='replace').strip()[:200]})
print(json.dumps({'serial':serial,'mode':'Android sysfs read-only','captured_utc':datetime.now(timezone.utc).isoformat(),'reads':rows},indent=2))
