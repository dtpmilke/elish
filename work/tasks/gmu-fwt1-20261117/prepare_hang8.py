"""Version H8 wiring and explicit HANG epoch kind. No device access."""
from pathlib import Path
h=Path(__file__).resolve().parent
def read(p):return (h/p).read_text(encoding='utf-8-sig')
def write(p,s):return (h/p).write_text(s,encoding='utf-8-sig',newline='\r\n')
e=read('write_capture_epoch.py');old="epoch={'tag':a.tag,'BootId':a.boot_id"
assert e.count(old)==1
write('write_capture_epoch8.py',e.replace(old,"epoch={'StopKind':'HANG','tag':a.tag,'BootId':a.boot_id"))
(h/'capture-hang8-base.ps1').write_bytes((h/'capture-hang7-base.ps1').read_bytes())
old_install="""if($event -eq 'HANG'){
                & powershell.exe -NoProfile -ExecutionPolicy Bypass -File (Join-Path $PSScriptRoot 'native-wddm-review/driver-cp-snapshot.ps1') -Mode Install -Tag $Tag -KdDir $KdDir
                if($LASTEXITCODE -ne 0){throw 'Driver CP observer install unresolved; HOLD, inspect bp16 and sender state'}
            }"""
new_install="""if(Test-Path -LiteralPath (Join-Path $KdDir "log/$Tag-capture-epoch.json")){
                & powershell.exe -NoProfile -ExecutionPolicy Bypass -File (Join-Path $PSScriptRoot 'native-wddm-review/driver-cp-snapshot8.ps1') -Mode Install -SourceKind $event -Tag $Tag -KdDir $KdDir
                if($LASTEXITCODE -ne 0){throw 'Driver CP observer install unresolved; HOLD, inspect bp16 and sender state'}
            } else { 'DRIVER_CP_UNAVAILABLE_NO_SOURCE_EPOCH' }"""
jobs=[('capture-hang7-hang.ps1','capture-hang8-hang.ps1',[("'capture-hang7-base.ps1'","'capture-hang8-base.ps1'"),("'buffer-review/HANG7/capture_ib_ram.py'","'buffer-review/HANG8/capture_ib_ram.py'"),("'write_capture_epoch.py'","'write_capture_epoch8.py'")]),
      ('capture-hang7.ps1','capture-hang8.ps1',[("'capture-hang7-hang.ps1'","'capture-hang8-hang.ps1'"),("'buffer-review/HANG7/capture_ib_ram.py'","'buffer-review/HANG8/capture_ib_ram.py'")]),
      ('observe-hang7.ps1','observe-hang8.ps1',[("'capture-hang7.ps1'","'capture-hang8.ps1'"),(old_install,new_install)]),
      ('run-hang7.ps1','run-hang8.ps1',[("'observe-hang7.ps1'","'observe-hang8.ps1'")])]
for src,dst,changes in jobs:
    s=read(src)
    for old,new in changes:
        assert s.count(old)==1,(src,old)
        s=s.replace(old,new)
    write(dst,s)
print('HANG8_PREPARED; independent final broker/helper/source review required')
