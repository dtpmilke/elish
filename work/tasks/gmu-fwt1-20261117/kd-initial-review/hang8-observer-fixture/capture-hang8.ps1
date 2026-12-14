param($Event,$Tag,$KdDir)
Add-Content (Join-Path $KdDir 'calls.txt') "capture:$Event"
if($env:H8_OBSERVER_CASE -eq 'CAPTUREFAIL'){throw 'Mock capture failure'}
if($env:H8_OBSERVER_CASE -ne 'SMMUCORE'){Set-Content (Join-Path $KdDir "log/$Tag-capture-epoch.json") '{}'}
