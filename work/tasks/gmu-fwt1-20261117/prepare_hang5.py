"""Versioned depth1 integration; no device I/O. Preserve accepted HANG4 wiring."""
from pathlib import Path
h=Path(__file__).resolve().parent
jobs=[('capture-hang4-hang.ps1','capture-hang5-hang.ps1',[("'buffer-review/HANG4/capture_ib_ram.py'","'buffer-review/HANG5/capture_ib_ram.py'")]),
      ('capture-hang4.ps1','capture-hang5.ps1',[("'capture-hang4-hang.ps1'","'capture-hang5-hang.ps1'"),("'buffer-review/HANG4/capture_ib_ram.py'","'buffer-review/HANG5/capture_ib_ram.py'")]),
      ('observe-hang4.ps1','observe-hang5.ps1',[("'capture-hang4.ps1'","'capture-hang5.ps1'")]),
      ('run-hang4.ps1','run-hang5.ps1',[("'observe-hang4.ps1'","'observe-hang5.ps1'")])]
for src,dst,changes in jobs:
    s=(h/src).read_text(encoding='utf-8-sig')
    for old,new in changes:
        assert s.count(old)==1,(src,old)
        s=s.replace(old,new)
    (h/dst).write_text(s,encoding='utf-8-sig',newline='\r\n')
print('HANG5_WIRING_PREPARED; independent broker/wiring review required')
