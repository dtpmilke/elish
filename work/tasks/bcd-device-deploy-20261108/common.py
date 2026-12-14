from pathlib import Path
import subprocess,hashlib,json,shutil,datetime
D=Path(__file__).resolve().parent
ADB='C:/Users/localuser/AppData/Local/Microsoft/WinGet/Packages/Google.PlatformTools_Microsoft.Winget.Source_8wekyb3d8bbwe/platform-tools/adb.exe'
BASE=[ADB,'-s','ELISH_SERIAL']
OLD='858780c1e479629e4872d482d1e4e68f8704b77805ff33d9c00dc66f6bfe59bb'
NEW='8ec5739217605e6a29024623265ee4eb3605f26e47fc31b24a908e85cb4468ad'
FIXED='8ab37b34a5cff112f5b48b090d829c67486ff1da92a57b83c28f2623049d6c30'
SIZE=1073741824
OFFSET=7933952
BLOCK=OFFSET//4096
assert OFFSET%4096==0
REMOTE='/data/local/tmp/elish-bcd-deploy-20261108'
def hashfile(p):
    with Path(p).open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
def shell(script,name,timeout=120):
    p=subprocess.run(BASE+['shell','-T','su'],input=('set -e\n'+script+'\nprintf "\\nELISH_OK\\n"\nexit\n').encode(),capture_output=True,timeout=timeout)
    (D/(name+'.stdout')).write_bytes(p.stdout);(D/(name+'.stderr')).write_bytes(p.stderr)
    text=p.stdout.decode(errors='replace').replace('\r','')
    assert p.returncode==0 and text.rstrip().endswith('ELISH_OK'),(name,p.returncode,text,p.stderr)
    return text
def identity(name):
    text=shell('id\ngetprop ro.product.device\ncat /sys/class/block/sda35/uevent\nblockdev --getsize64 /dev/block/sda35\ncat /proc/self/mountinfo',name)
    assert 'uid=0(root)' in text and '\nelish\n' in text and 'PARTNAME=esp\n' in text and '\n1073741824\n' in text
    major=next(x[6:] for x in text.splitlines() if x.startswith('MAJOR='));minor=next(x[6:] for x in text.splitlines() if x.startswith('MINOR='))
    assert not any(len(x.split())>5 and x.split()[2]==major+':'+minor for x in text.splitlines()),'MOUNTED ESP STOP'
    return text
def remote_hash(name):
    t=shell('sha256sum /dev/block/sda35',name);h=t.split()[0]
    assert len(h)==64 and all(c in '0123456789abcdef' for c in h)
    return h
def snapshot(name,expected):
    p=D/(name+'.img');assert not p.exists()
    assert shutil.disk_usage(D).free>SIZE+100000000
    before=remote_hash(name+'-hash-before');assert before==expected,(name,before,expected)
    with p.open('xb') as out,(D/(name+'.stderr')).open('xb') as err:
        result=subprocess.run(BASE+['exec-out','su','-c','cat /dev/block/sda35'],stdout=out,stderr=err,stdin=subprocess.DEVNULL,timeout=240)
    assert result.returncode==0 and p.stat().st_size==SIZE
    actual=hashfile(p);after=remote_hash(name+'-hash-after')
    assert before==actual==after==expected,(name,before,actual,after)
    return p
if __name__=='__main__':
    assert not (D/'preflight.json').exists()
    p=subprocess.run(BASE+['get-state'],capture_output=True,timeout=20)
    assert p.returncode==0 and p.stdout.strip()==b'device'
    identity('identity-preflight')
    print(shell('command -v dd\ndd --help\ncommand -v sync\nsync --help\ncommand -v blockdev\nblockdev --help\ncat /sys/class/power_supply/battery/capacity\ncat /sys/class/power_supply/battery/status\ndf -k /data/local/tmp','tools'),flush=True)
    p=snapshot('before',OLD)
    r={'success':True,'snapshot':str(p),'sha256':hashfile(p),'block':BLOCK,'offset':OFFSET,'size':32768,'utc':datetime.datetime.now(datetime.timezone.utc).isoformat(),'no_partition_writes':True}
    (D/'preflight.json').write_text(json.dumps(r,indent=2),encoding='utf8');print(json.dumps(r,indent=2))
