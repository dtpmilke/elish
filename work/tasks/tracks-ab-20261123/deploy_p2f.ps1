$dir = 'C:\Windows\System32\DriverStore\FileRepository\qcdx8250.inf_arm64_a5505ccbf9897acf'
$liveFile = "$dir\qcdxkm8250.sys"
$newFile = 'C:\elish\qcdxkm8250.sys'
$oldFile = "$dir\qcdxkm8250.sys.p2e.old"

$res = @{}
$res['p2f_staged_sha1'] = (Get-FileHash $newFile -Algorithm SHA1).Hash
$res['p2e_current_sha1'] = (Get-FileHash $liveFile -Algorithm SHA1).Hash

Write-Host "Renaming current driver to p2e.old..."
Rename-Item -Path $liveFile -NewName 'qcdxkm8250.sys.p2e.old' -Force

Write-Host "Copying p2f staged driver into place..."
Copy-Item -Path $newFile -Destination $liveFile -Force

$res['deployed_sha1'] = (Get-FileHash $liveFile -Algorithm SHA1).Hash
$res['p2e_old_sha1'] = (Get-FileHash $oldFile -Algorithm SHA1).Hash

$res | ConvertTo-Json | Set-Content 'C:\elish\deploy_p2f_result.json'
