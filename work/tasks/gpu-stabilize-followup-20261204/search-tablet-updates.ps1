$ErrorActionPreference='Stop'
$s=New-Object -ComObject Microsoft.Update.Session
$q=$s.CreateUpdateSearcher()
$r=$q.Search("IsInstalled=0 and IsHidden=0 and Type='Software'")
'UPDATE_COUNT={0}' -f $r.Updates.Count
for($i=0;$i -lt [Math]::Min($r.Updates.Count,12);$i++){
  $u=$r.Updates.Item($i)
  '{0} | KB={1} | Downloaded={2}' -f $u.Title,(@($u.KBArticleIDs) -join ','),$u.IsDownloaded
}
