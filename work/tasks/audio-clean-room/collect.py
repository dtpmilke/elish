from pathlib import Path
import base64, json, subprocess, sys
ROOT=Path('C:/elish-pc')
HERE=ROOT/'work/tasks/audio-clean-room'
phase='details' if '--details' in sys.argv else 'live'
args=[a for a in sys.argv[1:] if a!='--details']
script=HERE/('probe-minimal.ps1' if phase=='details' else 'probe-fast.ps1')
if args == ['validate']:
    code="$t=$null; $e=$null; [System.Management.Automation.Language.Parser]::ParseFile('"+script.as_posix()+"',[ref]$t,[ref]$e) | Out-Null; if($e.Count){$e | Format-List; exit 1}; 'PARSE_OK'"
    result=subprocess.run(['powershell.exe','-NoProfile','-NonInteractive','-EncodedCommand',base64.b64encode(code.encode('utf-16le')).decode()],capture_output=True)
    print(result.stdout.decode('utf-8',errors='replace')); print(result.stderr.decode('utf-8',errors='replace'));sys.exit(result.returncode)
if args != ['collect']:
    raise SystemExit('Use validate or collect [--details]')
out=HERE/(phase+'.json')
if out.exists(): raise SystemExit('Refusing to overwrite live.json')
cmd=['ssh','-o','BatchMode=yes','-o','ConnectTimeout=10','-o','StrictHostKeyChecking=yes','-o','HostKeyAlias=192.0.2.1','-o',f'UserKnownHostsFile={ROOT.as_posix()}/secrets/known_hosts.elish','-i',f'{ROOT.as_posix()}/secrets/elish_ed25519','user@192.0.2.1','powershell -NoProfile -NonInteractive -EncodedCommand '+base64.b64encode(script.read_text(encoding='utf-8').encode('utf-16le')).decode()]
try:
    r=subprocess.run(cmd,stdin=subprocess.DEVNULL,capture_output=True,timeout=45)
except subprocess.TimeoutExpired as exc:
    print('TIMEOUT stdout:',(exc.stdout or b'').decode('utf-8',errors='replace'))
    print('TIMEOUT stderr:',(exc.stderr or b'').decode('utf-8',errors='replace'))
    raise SystemExit(124)
if r.returncode:
    print(r.stderr.decode('utf-8',errors='replace')); raise SystemExit(r.returncode)
data=json.loads(r.stdout.decode('utf-8-sig'))
with out.open('x',encoding='utf-8') as f:json.dump(data,f,ensure_ascii=False,indent=2)
if phase=='details':
    print('Details nodes:',len(data['Nodes']),'Evidence:',out)
else:
    print(json.dumps({k:v for k,v in data.items() if k not in ['PnP','Endpoints']},ensure_ascii=False,indent=2))
    print('PnP count:',len(data['PnP']),'Endpoints:',len(data['Endpoints']),'Evidence:',out)
