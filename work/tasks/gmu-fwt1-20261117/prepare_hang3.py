from pathlib import Path
h=Path(__file__).resolve().parent
for src,dst in [('observe-hang2.ps1','observe-hang3.ps1'),('run-hang2.ps1','run-hang3.ps1')]:
 s=(h/src).read_text(encoding='utf-8-sig').replace("'capture-hang2.ps1'","'capture-hang3.ps1'").replace("'observe-hang2.ps1'","'observe-hang3.ps1'")
 (h/dst).write_text(s,encoding='utf-8-sig',newline='\r\n')
print('HANG3_INTEGRATION_BUILT; source and independent review required')
