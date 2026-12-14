"""First-HANG bounded RAM walk integration; no device access."""
from pathlib import Path
h=Path(__file__).resolve().parent
for src,dst in [('observe-hang1.ps1','observe-hang2.ps1'),('run-hang1.ps1','run-hang2.ps1')]:
    text=(h/src).read_text(encoding='utf-8-sig').replace("'capture-hang1.ps1'","'capture-hang2.ps1'").replace("'observe-hang1.ps1'","'observe-hang2.ps1'")
    (h/dst).write_text(text,encoding='utf-8-sig',newline='\r\n')
print('HANG2_INTEGRATION_PREPARED; broker independent review required')
