$ErrorActionPreference='Stop'
$targets=@(
  'C:\Users\localuser\Downloads\FlatOut 2',
  'C:\Users\localuser\Downloads\Veyra-2.2.1-NVIDIA-win64-setup.exe',
  'C:\Users\localuser\Downloads\Veyra-2.2.2-NVIDIA-win64-setup.exe',
  'C:\Users\localuser\Downloads\a1830-backup-20261112-232906\images\mmcblk0-wifi.img.partial',
  'C:\Users\localuser\Downloads\a1830-backup-20261112-232906\images\mmcblk0.img.partial',
  'C:\Users\localuser\Downloads\stick-ow.pro_OpenWorld ML_Store Edition\stick-ow.pro_OpenWorld_ML_Store_Edition.img',
  'C:\Users\localuser\Documents\debloat\firmware\T653T02\img\product.img',
  'C:\Users\localuser\Downloads\V8-T615T03-LF1V592\update.img',
  'C:\Users\localuser\Downloads\V8-T615T03-LF1V418\update.img'
)
$items=@()
foreach($p in $targets){ if(Test-Path -LiteralPath $p){ $items += Get-Item -LiteralPath $p -Force } }
$bytes=0
foreach($item in $items){
  if($item.PSIsContainer){ $n=(Get-ChildItem -LiteralPath $item.FullName -Recurse -File -Force -ErrorAction SilentlyContinue | Measure-Object Length -Sum).Sum }
  else { $n=$item.Length }
  $bytes += [int64]$n
}
Write-Host ("DELETE_COUNT={0} DELETE_BYTES={1}" -f $items.Count,$bytes)
foreach($item in $items){ Remove-Item -LiteralPath $item.FullName -Recurse -Force -ErrorAction Stop }
Get-Volume -DriveLetter C | Select-Object SizeRemaining
