param($Event,$Tag,$KdDir,[switch]$ValidateOnly);"delegate:$Event"|Set-Content (Join-Path $KdDir "delegated.txt")
