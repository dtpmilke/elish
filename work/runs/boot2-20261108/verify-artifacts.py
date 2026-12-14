from pathlib import Path
import hashlib
import subprocess

root = Path('C:/elish-pc/work/runs')
a = root / 'hive-20261108-afterboot'
b = root / 'boot2-20261108/out2'
for name, p in [('journal-before', a / 'System.evtx'), ('journal-after', b / 'System2.evtx'), ('hive-before', a / 'SYSTEM.v2'), ('hive-after', b / 'SYSTEM.boot2')]:
    if not p.exists():
        print(name, 'MISSING', str(p))
        continue
    print(name, p.stat().st_size, hashlib.sha256(p.read_bytes()).hexdigest())
commands = a / 'verify-bcd-types.txt'
commands.write_text('cd \\Objects\\{9dea862c-5cdd-4e70-acc1-f32b344d4795}\\Elements\\24000002\nlsval\n', encoding='ascii', newline='\n')
for name in ['BCD', 'BCD.before-bootseq']:
    p = a / name
    print('BCD_FILE', name, 'exists', p.exists())
    if not p.exists():
        continue
    with commands.open('rb') as stream:
        result = subprocess.run(['wsl', '-d', 'Ubuntu-24.04', '--', 'hivexsh', '/mnt/c/elish-pc/work/runs/hive-20261108-afterboot/' + name], stdin=stream, stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
    print(result.stdout.decode('utf-8', errors='replace'))
    print('EXIT', result.returncode)
