$ErrorActionPreference='Continue'
function Size([string]$p){
  if(!(Test-Path -LiteralPath $p)){return [pscustomobject]@{Path=$p;GiB=0;Count=0}}
  $n=0;$b=0L;$st=[Collections.Generic.Stack[IO.DirectoryInfo]]::new();$st.Push([IO.DirectoryInfo]$p)
  while($st.Count){$d=$st.Pop();try{foreach($e in $d.EnumerateFileSystemInfos()){if($e.Attributes -band [IO.FileAttributes]::ReparsePoint){continue};if($e -is [IO.DirectoryInfo]){$st.Push($e)}else{$b+=$e.Length;$n++}}}catch{}}
  [pscustomobject]@{Path=$p;GiB=('{0:F3}' -f ($b/1GB));Count=$n}
}
$roots=@('C:\Games\FO2-warp-20261125','C:\Games\NFSU-install-20261125','C:\Games\Need for Speed - Underground (USA) (En,Fr,De,Es,It,Nl,Sv,Zh,Ko)','C:\Games\dgVoodoo2','C:\elishpkg','C:\Temp')
$roots | ForEach-Object {Size $_}
Get-ChildItem -LiteralPath 'C:\' -Directory -Filter 'found.*' -Force | ForEach-Object {Size $_.FullName}
