# tune_cpu_burst.ps1
$subProc = '54533251-82be-4824-96c1-47b60b740d00'
$perfEpp = '36687f9e-e3a5-4dbf-b1dc-15eb381c6863'
$perfIncTime = '2ddd5a84-5a71-437e-912a-db0b8c788732' # Time check increase
$perfDecTime = 'dfd10d17-d5eb-45dd-877a-9a34ddd15c82' # Time check decrease

# Set EPP to 0 (Performance) on AC, 25 on DC
powercfg /setacvalueindex SCHEME_CURRENT $subProc $perfEpp 0
powercfg /setdcvalueindex SCHEME_CURRENT $subProc $perfEpp 25

# Reduce time check to increase frequency (instant ramp up)
powercfg /setacvalueindex SCHEME_CURRENT $subProc $perfIncTime 1
powercfg /setdcvalueindex SCHEME_CURRENT $subProc $perfIncTime 1

powercfg /setactive SCHEME_CURRENT

Write-Host "CPU burst settings applied successfully!"
