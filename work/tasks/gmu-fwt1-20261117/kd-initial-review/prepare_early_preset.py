"""Create isolated early-HFI preset; never change the accepted root preset."""
from pathlib import Path
import hashlib

HERE=Path(__file__).resolve().parent
source=HERE.parent/'preset-fwt3.kd'
data=source.read_bytes()
assert hashlib.sha1(data).hexdigest()=='5f53e7ae772d7d43a7d8b3fb323dc853b4131a50'
lines=data.decode('utf-8-sig').splitlines()
out=[]
trap='bu14 qcdxkm8250+0x10920 ".if ((@w0 == 0x497) && (@lr == qcdxkm8250+0x2bec5c)) { bd 14; r $t18 = @x21; r $t17 = @x19; .echo [HFI-EARLY-STOP]; r pc; r lr; r w0; r w1; r w8; r w9; r x19; r x21; .catch { dd @$t18+0x196c L2 }; .catch { dd @$t17+0x20 L4 }; .catch { dq fffff780`00000008 L1 } } .else { g }"'
for line in lines:
    if line.startswith('r $t18 ='):
        out.append('r $t17 = 0')
    if line.startswith('bu11 '):
        cut=line.index('; ba14 ')
        tail=line.index(' }; .if (@$t9 <=',cut)
        line=line[:cut]+line[tail:]
    if line=='bl': out.append(trap)
    out.append(line)
assert not any('ba14' in line for line in out)
assert next(line for line in out if line.startswith('bu8 '))==next(line for line in lines if line.startswith('bu8 '))
assert len(out)==len(lines)+2
result='\n'.join(out)+'\n'
target=HERE/'preset-early-hfi.kd'
target.write_text(result,encoding='ascii')
print('source_sha1',hashlib.sha1(data).hexdigest())
print('candidate_sha256',hashlib.sha256(target.read_bytes()).hexdigest())
print('commands',sum(bool(x.strip()) and not x.startswith('#') for x in out))
