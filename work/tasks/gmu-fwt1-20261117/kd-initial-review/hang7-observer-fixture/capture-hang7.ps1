param($Event,$Tag,$KdDir)
Add-Content (Join-Path $KdDir 'calls.txt') "capture:$Event"
if($env:H7_OBSERVER_CASE -eq 'CAPTUREFAIL'){throw 'Mock capture failure'}
