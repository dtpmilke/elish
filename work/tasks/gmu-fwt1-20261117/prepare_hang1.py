"""Isolated first CP-hang RAM capture, unchanged p1x. No device access."""
from pathlib import Path
import hashlib

h=Path(__file__).resolve().parent
def put(name,text):
    (h/name).write_text(text,encoding='utf-8-sig' if name.endswith('.ps1') else 'utf-8',newline='\r\n')

preset=(h/'preset-early1.kd').read_text(encoding='utf-8-sig')
assert hashlib.sha256((h/'preset-early1.kd').read_bytes()).hexdigest()=='fb710e32260264be18936efbb69fe1f689e20134fd8cb2069a3a8d76f5da50b5'
old=next(x for x in preset.splitlines() if x.startswith('bu14 '))
new='bu15 qcdxkm8250+0x1b798 "bd 15; r $t18 = @x20; .echo [HANG-EARLY-STOP]; r pc; r w0; r w1; r w2; r w3; r x20; .catch { dd @$t18+0x196c L2 }; .catch { dq @$t18+0x13e0 L2 }; .catch { dq fffff780`00000008 L1 }"'
put('preset-hang1.kd',preset.replace(old,new))
observer=(h/'observe-early1.ps1').read_text(encoding='utf-8-sig')
observer=observer.replace("'preset-early1.kd'","'preset-hang1.kd'").replace('HFI-EARLY-STOP','HANG-EARLY-STOP')
observer=observer.replace("{ 'HFI' } else { 'SMMU' }","{ 'HANG' } else { 'SMMU' }")
observer=observer.replace("'capture-early1.ps1'","'capture-hang1.ps1'").replace('bc 12; bc 14','bc 12; bc 15')
put('observe-hang1.ps1',observer)
runner=(h/'run-early1.ps1').read_text(encoding='utf-8-sig').replace("'preset-early1.kd'","'preset-hang1.kd'").replace("'observe-early1.ps1'","'observe-hang1.ps1'")
put('run-hang1.ps1',runner)
for n in ['preset-hang1.kd','observe-hang1.ps1','run-hang1.ps1']:
    print(n,hashlib.sha256((h/n).read_bytes()).hexdigest())
