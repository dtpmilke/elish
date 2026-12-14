import subprocess, shutil, json
from pathlib import Path
exe=shutil.which('hermes')
if not exe: raise SystemExit('Hermes launcher not found')
root=Path('C:/elish-pc/work/tasks')
rows=[('recovery-bcd-audit','Audit BCD and evidence freshness'),('recovery-bcd-local-fix','Prepare and verify local BCD correction'),('recovery-device-gate','Coordinator gate: restore control channel')]
ids=[]
for key,title in rows:
    cmd=[exe,'kanban','--board','elish','create',title,'--body-file',str(root/(key+'.md')),'--initial-status','blocked','--idempotency-key','elish-'+key+'-20261108','--max-retries','1','--max-runtime','180s','--json']
    if ids: cmd.extend(['--parent',ids[-1]])
    r=subprocess.run(cmd,capture_output=True)
    if r.returncode:
        print(r.stderr.decode('utf-8',errors='replace')); raise SystemExit(r.returncode)
    text=r.stdout.decode('utf-8-sig',errors='replace')
    print(text)
    data=json.loads(text)
    task=data.get('task', data)
    ids.append(str(task['id']))
print('=== Read-back ===')
r=subprocess.run([exe,'kanban','--board','elish','list'],capture_output=True)
print(r.stdout.decode('utf-8',errors='replace'))
raise SystemExit(r.returncode)
