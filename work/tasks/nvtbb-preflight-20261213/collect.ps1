$ErrorActionPreference='Stop'
$adb="C:/Users/localuser/AppData/Local/Microsoft/WinGet/Packages/Google.PlatformTools_Microsoft.Winget.Source_8wekyb3d8bbwe/platform-tools/adb.exe"; 
function Read-ElishTouch([string]$query){
 $r=& $adb -s ELISH_SERIAL shell -T $query
 if($LASTEXITCODE -ne 0){throw "ADB failed: $LASTEXITCODE"}
 return $r
}
if((& $adb -s ELISH_SERIAL get-state) -ne 'device'){throw 'No device'}
if(((Read-ElishTouch 'getprop ro.serialno; getprop ro.product.device; getprop sys.boot_completed') -join ',') -ne 'ELISH_SERIAL,elish,1'){throw 'Identity mismatch'}
$m='/data/local/tmp/elish-nvt-config-ro-1213'
$check='set -e; d=/dev/block/by-name/win; test "$(readlink -f "$d")" = /dev/block/sda36; if grep -E "sda36 |by-name/win |elish-nvt-config-ro-1213 " /proc/mounts; then exit 2; fi; test ! -e /data/local/tmp/elish-nvt-config-ro-1213; echo UNMOUNTED'
Read-ElishTouch "su -c '$check'"
$folder=Join-Path $PSScriptRoot (Get-Date -Format 'yyyyMMdd-HHmmss')
New-Item -ItemType Directory -Path $folder |Out-Null
$mount='set -e; m=/data/local/tmp/elish-nvt-config-ro-1213; mkdir "$m"; /system_ext/bin/mount.ntfs -o ro,norecover /dev/block/by-name/win "$m" || { rmdir "$m"; exit 1; }'
Read-ElishTouch "su -c '$mount'"
try {
 Read-ElishTouch "su -c 'grep `" $m fuseblk ro,`" /proc/mounts'"
 foreach($name in 'Windows/System32/drivers/nvtbb.sys','Windows/System32/config/SYSTEM'){
  $source="$m/$name"
  $meta=Read-ElishTouch "su -c 'if test -f $source; then stat -c %s $source; sha256sum $source; else echo MISSING; fi'"
  if($meta -eq 'MISSING'){"MISSING $name";continue}
  $path=Join-Path $folder (Split-Path $name -Leaf)
  $pi=[Diagnostics.ProcessStartInfo]::new($adb)
  $pi.UseShellExecute=$false
  $pi.RedirectStandardOutput=$true
  foreach($a in @('-s','ELISH_SERIAL','exec-out','su','-c',"cat $source")){$pi.ArgumentList.Add($a)}
  $f=[IO.File]::Open($path,'CreateNew','Write','None')
  try{$p=[Diagnostics.Process]::Start($pi);$p.StandardOutput.BaseStream.CopyTo($f);$p.WaitForExit()
      if($p.ExitCode -or $f.Length -ne [long]$meta[0]){throw 'Incomplete copy'}
  }finally{$f.Dispose()}
  $hash=(Get-FileHash $path).Hash
  if($hash -ne ($meta[1] -split ' ')[0]){throw 'SHA256 mismatch'}
  "$path $hash"
 }
}finally{
 Read-ElishTouch "su -c 'umount $m && rmdir $m'"
 Read-ElishTouch "su -c '$check'"
}

