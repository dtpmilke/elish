$d = 'C:\elish\diag\sleep-S3'; New-Item -ItemType Directory -Force $d | Out-Null
cmd /c "powercfg /sleepstudy /output $d\sleepstudy.html 2>&1"
cmd /c 'powercfg /requests 2>&1' | Out-File "$d\requests.txt" -Encoding utf8
(Get-Item "$d\sleepstudy.html").Length
