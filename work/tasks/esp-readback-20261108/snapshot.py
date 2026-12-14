from pathlib import Path
import subprocess,hashlib,json,datetime,shutil
D=Path(__file__).resolve().parent
ADB='C:/Users/localuser/AppData/Local/Microsoft/WinGet/Packages/Google.PlatformTools_Microsoft.Winget.Source_8wekyb3d8bbwe/platform-tools/adb.exe'
base=[ADB,'-s','ELISH_SERIAL'];img=D/'esp-sda35.img'
def shell(script,name):
    p=subprocess.run(base+['shell','-T','su'],input=(script+'\nexit\n').encode(),capture_output=True,timeout=120)
    (D/(name+'.stdout')).write_bytes(p.stdout);(D/(name+'.stderr')).write_bytes(p.stderr)
    if p.returncode:raise RuntimeError((name,p.returncode,p.stderr))
    return p.stdout.decode().replace('\r','')
assert not img.exists(),'REFUSE OVERWRITE'
assert shutil.disk_usage(D).free>3*1073741824,'INSUFFICIENT DISK'
info=shell('set -e\nid\ngetprop ro.product.device\ncat /sys/class/block/sda35/uevent\nblockdev --getsize64 /dev/block/sda35\ncat /proc/self/mountinfo','identity')
assert 'uid=0(root)' in info and '\nelish\n' in info
assert 'PARTNAME=esp\n' in info,info
assert '\n1073741824\n' in info
major=next(s[6:] for s in info.splitlines() if s.startswith('MAJOR='));minor=next(s[6:] for s in info.splitlines() if s.startswith('MINOR='))
assert not any(len(s.split())>5 and s.split()[2]==major+':'+minor for s in info.splitlines()),'ESP ALREADY MOUNTED: STOP'
def remote_hash(name):
    text=shell('set -e\nsha256sum /dev/block/sda35',name)
    token=text.strip().split()[0];assert len(token)==64 and all(c in '0123456789abcdef' for c in token),repr(text)
    return token
start=datetime.datetime.now(datetime.timezone.utc).isoformat();before=remote_hash('sha256-before')
with img.open('xb') as out,(D/'read.stderr').open('xb') as err:
    p=subprocess.run(base+['exec-out','su','-c','cat /dev/block/sda35'],stdout=out,stderr=err,stdin=subprocess.DEVNULL,timeout=240)
assert p.returncode==0,p.returncode
assert img.stat().st_size==1073741824,img.stat().st_size
h=hashlib.file_digest(img.open('rb'),'sha256').hexdigest();after=remote_hash('sha256-after')
assert h==before==after,{'before':before,'local':h,'after':after}
r={'success':True,'serial':'ELISH_SERIAL','partition':'/dev/block/sda35','partname':'esp','size':img.stat().st_size,'sha256':h,'device_before':before,'device_after':after,'start_utc':start,'end_utc':datetime.datetime.now(datetime.timezone.utc).isoformat(),'method':'exec-out su -c cat, no mount or device file writes'}
(D/'snapshot.json').write_text(json.dumps(r,indent=2),encoding='utf8');print(json.dumps(r,indent=2))
