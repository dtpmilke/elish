from pathlib import Path
import subprocess
D=Path(__file__).resolve().parent
script='/mnt/c/elish-pc/work/tasks/esp-fat-check-20261108/check-fat.sh'
p=subprocess.run(['wsl.exe','-d','Ubuntu-24.04','--','sh','-n',script],capture_output=True,timeout=20)
assert p.returncode==0,(p.stdout,p.stderr)
p=subprocess.run(['wsl.exe','-d','Ubuntu-24.04','--','sh',script],capture_output=True,timeout=120)
(D/'fsck.stdout.txt').write_bytes(p.stdout);(D/'fsck.stderr.txt').write_bytes(p.stderr)
print('EXIT',p.returncode);print(p.stdout.decode(errors='replace'));print(p.stderr.decode(errors='replace'))
raise SystemExit(p.returncode)
