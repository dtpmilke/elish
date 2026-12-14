$ErrorActionPreference = 'Stop'
$run = 'C:\elish-pc\work\tasks\gpu-stabilize-followup-20261204\kd-dwm-save-20261205e'
$ready = Join-Path $run 'save-consumer-ready.json'
Remove-Item -LiteralPath $ready -Force -ErrorAction SilentlyContinue
$p = Start-Process powershell -WindowStyle Hidden -PassThru -ArgumentList @(
    '-NoProfile','-ExecutionPolicy','Bypass','-File','C:\elish-pc\work\tasks\gpu-stabilize-followup-20261204\read-first-ib-save-held.ps1',
    '-RunTag','dwm-save-20261205e','-BootId','1','-HoldBudgetSeconds','10'
)
$deadline = (Get-Date).AddSeconds(8)
$rdy = $null
do {
    Start-Sleep -Milliseconds 150
    $rdy = Get-Content -LiteralPath $ready -Raw -ErrorAction SilentlyContinue | ConvertFrom-Json -ErrorAction SilentlyContinue
} until ($rdy -and (((Get-Date) - [datetime]$rdy.Utc).TotalSeconds -lt 12) -or ((Get-Date) -gt $deadline))
if (-not $rdy) { throw "SAVE consumer did not become ready; pid=$($p.Id)" }
Write-Output ("CONSUMER_PID={0} READY={1}" -f $p.Id, ($rdy | ConvertTo-Json -Compress))
