$all = Get-CimInstance Win32_Process
function Show($pid_, $ind) {
  $p = $all | Where-Object { $_.ProcessId -eq $pid_ }
  if ($p) { "{0}{1} {2} [{3}] {4}" -f $ind, $p.ProcessId, $p.Name, $p.CreationDate.ToString('HH:mm:ss'), ($p.CommandLine.Substring(0,[Math]::Min(110,$p.CommandLine.Length))) }
  $all | Where-Object { $_.ParentProcessId -eq $pid_ } | ForEach-Object { Show $_.ProcessId ($ind + '  ') }
}
foreach ($x in 18664,16824) { Show $x ''; '---' }
