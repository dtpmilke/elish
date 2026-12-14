param([ValidateSet('prepare','observe','collect','cleanup','cancel')][string]$Action)
$ErrorActionPreference='Stop'
$ssh='C:/Program Files/Git/usr/bin/ssh.exe'
$scp='C:/Program Files/Git/usr/bin/scp.exe'
$opts=@('-o','HostKeyAlias=192.0.2.1','-o','StrictHostKeyChecking=yes','-o','ConnectTimeout=5','-o','BatchMode=yes','-i','C:/elish-pc/secrets/elish_ed25519')
$peer='user@192.0.2.1'
$dest='C:/elish/pkg/r12frame1'
switch($Action){
 'prepare'{
    & $ssh @opts $peer "powershell -NoProfile -Command ""New-Item -ItemType Directory -Path $dest -ErrorAction Stop"""
    if($LASTEXITCODE){throw 'Remote directory unavailable'}
    & $scp @opts "$PSScriptRoot/setup.ps1" "$PSScriptRoot/../oneframe-arm64.exe" "$PSScriptRoot/../capture.ps1" "${peer}:/elish/pkg/r12frame1/"
    if($LASTEXITCODE){throw 'Upload failed'}
    & $ssh @opts $peer "powershell -NoProfile -ExecutionPolicy Bypass -File $dest/setup.ps1"
 }
 'observe'{ & $ssh @opts $peer "powershell -NoProfile -Command ""Get-ScheduledTaskInfo Elish-R12-OneFrame | Format-List LastRunTime,LastTaskResult; Get-Process explorer,oneframe-arm64 -ErrorAction SilentlyContinue | Format-Table Id,SessionId,Name; Get-ChildItem $dest/result -ErrorAction SilentlyContinue | Format-Table Name,Length; Get-Content $dest/result/oneframe.log -Tail 18 -ErrorAction SilentlyContinue""" }
 'cancel'{ & $ssh @opts $peer 'powershell -NoProfile -ExecutionPolicy Bypass -File C:/elish/pkg/hfi1r10/autostart-prep.ps1 -Cancel' }
 'collect'{ & $scp @opts -r "${peer}:/elish/pkg/r12frame1/result" "$PSScriptRoot/" }
 'cleanup'{ & $ssh @opts $peer 'powershell -NoProfile -Command "Unregister-ScheduledTask -TaskName Elish-R12-OneFrame -Confirm:$false -ErrorAction Stop"' }
}
exit $LASTEXITCODE

