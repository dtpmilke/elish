$d = (Get-ChildItem C:\elish\pkg\backup -Directory | Sort-Object Name | Select-Object -Last 1).FullName
$s = Get-Content -Raw -Encoding UTF8 "$d\state.json" | ConvertFrom-Json
"dir=$d files=$(@($s.files).Count) regs=$(@($s.regs).Count) newservices=$(@($s.newservices) -join ',')"
