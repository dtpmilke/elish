param([ValidateSet('HANG','SMMU')]$Event,$Tag,$KdDir)
"capture:$Event"|Add-Content (Join-Path $KdDir 'calls.txt')
if($env:HANG1_TEST_CASE -eq 'FAIL'){throw 'Simulated capture failure'}
