"""Versioned integration for bounded initial/wrapped-ring IB selection; no device I/O."""
from pathlib import Path
h=Path(__file__).resolve().parent
jobs=[('capture-hang2.ps1','capture-hang4-hang.ps1',[("'buffer-review/HANG2/capture_ib_ram.py'","'buffer-review/HANG4/capture_ib_ram.py'")]),
      ('capture-hang3.ps1','capture-hang4.ps1',[("'capture-hang2.ps1'","'capture-hang4-hang.ps1'"),("'buffer-review/HANG3/capture_ib_ram.py'","'buffer-review/HANG4/capture_ib_ram.py'")]),
      ('observe-hang3.ps1','observe-hang4.ps1',[("'capture-hang3.ps1'","'capture-hang4.ps1'")]),
      ('run-hang3.ps1','run-hang4.ps1',[("'observe-hang3.ps1'","'observe-hang4.ps1'")])]
for src,dst,changes in jobs:
 s=(h/src).read_text(encoding='utf-8-sig')
 for old,new in changes:
  assert s.count(old)==1,(src,old)
  s=s.replace(old,new)
 (h/dst).write_text(s,encoding='utf-8-sig',newline='\r\n')
print('HANG4_WIRING_PREPARED; new broker independent review required')
