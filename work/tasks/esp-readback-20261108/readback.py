from pathlib import Path
import subprocess,sys,json,datetime
D=Path(__file__).resolve().parent
ADB=Path('C:/Users/localuser/AppData/Local/Microsoft/WinGet/Packages/Google.PlatformTools_Microsoft.Winget.Source_8wekyb3d8bbwe/platform-tools/adb.exe')
base=[str(ADB),'-s','ELISH_SERIAL']
if sys.argv[1:]!=['probe']:raise SystemExit('Only probe supported')
p=subprocess.run(base+['get-state'],capture_output=True,timeout=20)
assert p.returncode==0 and p.stdout.strip()==b'device',(p.stdout,p.stderr)
try:
    p=subprocess.run(base+['shell','-T','su'],input=(D/'probe.sh').read_bytes(),capture_output=True,timeout=25)
except subprocess.TimeoutExpired as e:
    (D/'probe.timeout.stdout').write_bytes(e.stdout or b'');(D/'probe.timeout.stderr').write_bytes(e.stderr or b'')
    print('TIMEOUT',repr(e.stdout),repr(e.stderr));raise SystemExit(2)
(D/'probe.stdout.txt').write_bytes(p.stdout);(D/'probe.stderr.txt').write_bytes(p.stderr)
print('UTC_HOST',datetime.datetime.now(datetime.timezone.utc).isoformat());print('RC',p.returncode);print(p.stdout.decode('utf8',errors='replace'));print(p.stderr.decode('utf8',errors='replace'))
raise SystemExit(p.returncode)
