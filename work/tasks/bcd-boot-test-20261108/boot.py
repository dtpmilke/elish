from pathlib import Path
import sys,json,hashlib,subprocess,time,datetime
sys.path.insert(0,str(Path(__file__).resolve().parent.parent/'bcd-device-deploy-20261108'))
from common import BASE,ADB,NEW,remote_hash,identity,hashfile
D=Path(__file__).resolve().parent
FB=str(Path(ADB).with_name('fastboot.exe'))
IMAGE=Path('C:/elish-pc/data/xe/elish-gpu/next/img/Mu-elish-v8g-zf0-resi14-mem0-ur20-lpiS3-u1.img')
def run(args,name,timeout=45):
 p=subprocess.run(args,capture_output=True,timeout=timeout)
 (D/(name+'.stdout')).write_bytes(p.stdout);(D/(name+'.stderr')).write_bytes(p.stderr)
 assert p.returncode==0,(name,p.returncode,p.stdout,p.stderr)
 return p.stdout.decode(errors='replace')+p.stderr.decode(errors='replace')
def utc():return datetime.datetime.now(datetime.timezone.utc).isoformat()
assert sys.argv[1:]==['boot-once-with-kd'],'EXPLICIT MODE REQUIRED'
assert not (D/'boot-attempt.json').exists(),'NO RETRY'
state=run(BASE+['get-state'],'adb-state');assert state.strip()=='device'
identity('identity-before-boot')
assert remote_hash('esp-before-boot')==NEW
assert IMAGE.is_file() and Path(FB).is_file()
with IMAGE.open('rb') as f:sha1=hashlib.file_digest(f,'sha1').hexdigest()
assert sha1.startswith('e95616d9'),('Unexpected image',sha1)
assert json.loads((D.parent/'bcd-device-deploy-20261108/install-v2-status.json').read_text())['success']
ready=run(['powershell.exe','-NoProfile','-ExecutionPolicy','Bypass','-File',str(D/'prepare-kd.ps1'),'-AndroidVerified'],'prepare-kd',timeout=45)
assert 'KD_FRESH_READY' in ready
print(ready,flush=True)
attempt={'utc':utc(),'serial':'ELISH_SERIAL','mode':'fastboot boot only, debug one-time BCD entry','image':str(IMAGE),'image_sha1':sha1,'image_sha256':hashfile(IMAGE),'esp_sha256':NEW,'no_flash':True}
with (D/'boot-attempt.json').open('x') as f:json.dump(attempt,f,indent=2)
print(run(BASE+['reboot','bootloader'],'reboot-bootloader'),flush=True)
end=time.monotonic()+60
while True:
 p=subprocess.run([FB,'devices'],capture_output=True,timeout=10)
 if p.returncode==0 and any(line.split()[:1]==['ELISH_SERIAL'] for line in p.stdout.decode(errors='replace').splitlines()):break
 assert time.monotonic()<end,'Fastboot not found; STOP'
 time.sleep(2)
print(run([FB,'-s','ELISH_SERIAL','getvar','serialno'],'fastboot-serial'),flush=True)
print(run([FB,'-s','ELISH_SERIAL','boot',str(IMAGE)],'fastboot-boot',timeout=180),flush=True)
(D/'boot-submitted.json').write_text(json.dumps({'utc':utc(),'success':True,'meaning':'temporary image accepted; NOT proof of Windows boot'},indent=2))
print('BOOT_SUBMITTED; leave kd running; observe fresh log')
