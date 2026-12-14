# ds-replace.ps1 -Inf <шаблон папки DriverStore> -Name <имя .sys> -New <путь к новому .sys> [-Sha1 <ожидаемый sha1>]
# Подмена .sys в DriverStore (и в System32\drivers, если там есть копия) — как для qcpep (takeown+icacls+Copy).
# Пример: .\ds-replace.ps1 -Inf 'qcdx8250.inf_arm64_*' -Name qcdxkm8250.sys -New C:\elish\gpu\qcdxkm8250.v2a.signed.sys -Sha1 57c0afc2a24082a820aa018e9ce73e68a81bdcb3
param([Parameter(Mandatory)][string]$Inf, [Parameter(Mandatory)][string]$Name, [Parameter(Mandatory)][string]$New, [string]$Sha1)
$ErrorActionPreference = 'Stop'
$h = (Get-FileHash $New -Algorithm SHA1).Hash.ToLower()
if ($Sha1 -and $h -ne $Sha1.ToLower()) { throw "sha1 нового файла $h != $Sha1" }
$targets = @(Get-ChildItem "C:\Windows\System32\DriverStore\FileRepository\$Inf\$Name" -EA SilentlyContinue) +
           @(Get-ChildItem "C:\Windows\System32\drivers\$Name" -EA SilentlyContinue)
if (-not $targets) { throw "не найдено: $Inf\$Name" }
foreach ($t in $targets) {
  # резерв — вне DriverStore: создать файл в папке FileRepository нельзя (папка тоже TrustedInstaller)
  $bd = "C:\elish\gpu\backup\$($t.Directory.Name)"; New-Item -ItemType Directory $bd -Force | Out-Null
  $bak = Join-Path $bd "$($t.Name).orig"
  takeown /f $t.FullName /a | Out-Null; icacls $t.FullName /grant '*S-1-5-32-544:F' | Out-Null
  if (-not (Test-Path $bak)) { Copy-Item $t.FullName $bak }
  Copy-Item $New $t.FullName -Force
  $h2 = (Get-FileHash $t.FullName -Algorithm SHA1).Hash.ToLower()
  "{0}  {1}  (резерв {2})" -f $h2, $t.FullName, $bak
  if ($h2 -ne $h) {
    # несовпадение: откатываем файл из бэкапа, не оставляем полукопию в DriverStore
    Copy-Item -LiteralPath $bak -Destination $t.FullName -Force
    throw "копия не совпала: $($t.FullName) — исходный файл восстановлен из $bak"
  }
}
