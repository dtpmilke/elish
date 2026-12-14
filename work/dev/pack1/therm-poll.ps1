$ErrorActionPreference = 'Continue'
'boot: ' + (Get-CimInstance Win32_OperatingSystem).LastBootUpTime
foreach ($i in 1..8) {
  $r = Get-ItemProperty HKLM:\SYSTEM\CurrentControlSet\Services\elishtsens\Readings
  '{0} Tmax={1} Cap={2} State=0x{3:X} Ovr={4} cpu-1-0={5} gpuss-0={6} cpuss-1={7} Status={8}' -f (Get-Date -Format T), $r.ThermTmax, $r.ThermCap, $r.ThermState, $r.ThermOverrides, $r.'cpu-1-0', $r.'gpuss-0', $r.'cpuss-1', $r.Status
  Start-Sleep 5
}
