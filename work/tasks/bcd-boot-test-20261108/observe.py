from pathlib import Path
import time,json,datetime,subprocess,sys
D=Path(__file__).resolve().parent
p=Path('C:/kd/out.log')
end=time.monotonic()+110
text=''
while time.monotonic()<end:
 text=p.read_text(errors='replace') if p.exists() else ''
 if 'DebugService2' in text or 'BugCheck' in text or 'Fatal System Error' in text:break
 time.sleep(2)
(D/'kd-first-observation.log').write_text(text,encoding='utf8')
print(text[-16000:])
sys.path.insert(0,str(D.parent/'bcd-device-deploy-20261108'))
from common import BASE,ADB
for label,args in [('adb',BASE+['get-state']),('fastboot',[str(Path(ADB).with_name('fastboot.exe')),'devices'])]:
 r=subprocess.run(args,capture_output=True,timeout=10)
 print(label,r.returncode,r.stdout.decode(errors='replace'),r.stderr.decode(errors='replace'))
