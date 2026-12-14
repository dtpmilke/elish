$ErrorActionPreference = 'Continue'
$names = 'aoss0','cpu-0-0','cpu-0-1','cpu-0-2','cpu-0-3','cpuss-0','cpuss-1','cpu-1-0','cpu-1-1','cpu-1-2','cpu-1-3','cpu-1-4','cpu-1-5','cpu-1-6','cpu-1-7','gpuss-0','aoss-1','cwlan','video','ddr','q6-hvx','camera','cmpss','npu','gpuss-1'
$n=0
foreach ($i in 1..45) {
  $r = Get-ItemProperty HKLM:\SYSTEM\CurrentControlSet\Services\elishtsens\Readings
  if ($r.ThermCap -gt 0 -and $n -lt 4) { $n++
    '{0} Tmax={1} Cap={2} State=0x{3:X} ValidMask=0x{4:X}' -f (Get-Date -Format T), $r.ThermTmax, $r.ThermCap, $r.ThermState, $r.ValidMask
    ($names | ForEach-Object { '{0}={1}' -f $_, $r.$_ }) -join ' '
  }
  Start-Sleep 1
}
"samples with cap>0: $n"
