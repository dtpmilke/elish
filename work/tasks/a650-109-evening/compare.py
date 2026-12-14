"""Compare the two 12 December 109 dumps and independent trap frame logs."""
from pathlib import Path
from hashlib import sha256
import re,struct
from datetime import datetime,timedelta,timezone
here=Path(__file__).resolve().parent
def check(ok,label):
    if not ok:raise ValueError(label)
for file,trap,stack in [
    (here.parent/'qcdx-0d1e/elish-109-3602b0cd447b.dmp','day-trap.log',here.parent/'qcdx-0d1e/pep-stack.log'),
    (here/'elish-109-d92dcfa4aa01.dmp','trap.log',here/'analysis.log')]:
    raw=file.read_bytes()
    digest=sha256(raw).hexdigest()
    check(digest[:12] in file.name and raw[:8]==b'PAGEDU64','identity')
    check(struct.unpack_from('<Q',raw,0xfa0)[0]==len(raw),'length')
    check(struct.unpack_from('<I',raw,0x38)[0]==0x109 and struct.unpack_from('<QQ',raw,0x50)==(6,24),'bugcheck')
    s=stack.read_text()
    seq=['qcpep8250+0xf3e8c','qcpep8250+0x46408','nt!IopDumpCallAddPagesCallbacks','nt!KeBugCheck2+0xae4','nt!KeBugCheckEx']
    pos=[s.index(label) for label in seq]
    check(pos==sorted(pos),'unwind order')
    t=(here/trap).read_text()
    check('f9400509' in t and 'x9,[x8,#8]' in t,'instruction')
    x8=int(re.search(r' x8=([0-9a-f]+)',t)[1],16)
    print(digest,'109 Arg3=6 Arg4=18h, secondary read',hex(x8+8))
log=(here/'analysis.log').read_text()
check('Unloaded modules:' in log and 'qcdxkm8250.s' in log.split('Unloaded modules:',1)[1],'unloaded')
check('20:03:08.348 2026 (UTC + 4:00)' in log and '0:36:28.536' in log,'clock')
crash=datetime.fromisoformat('2026-12-12T20:03:08.348+04:00')
audit=(here.parent/'a650-etw1212/audit.log').read_text()
event=next(line for line in audit.splitlines() if ' 410 ' in line and 'BasicDisplay' in line)
restore=datetime.fromisoformat(event.split()[0])
print('BasicDisplay to crash',crash-restore)
print('Approximate boot time',crash-timedelta(minutes=36,seconds=28.536))
print('PASS: same bugcheck class and secondary frame, originating writer unknown')
