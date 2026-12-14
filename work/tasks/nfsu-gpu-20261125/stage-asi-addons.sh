#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
target='user@192.0.2.1'
opts=(-o HostKeyAlias=192.0.2.1 -o StrictHostKeyChecking=yes -o BatchMode=yes -o ConnectTimeout=6 -i /c/elish-pc/secrets/elish_ed25519)
code='$ErrorActionPreference="Stop"; if ($env:COMPUTERNAME -ne "REDACTED") { throw "Wrong host" }; $folder="C:\Games\NFSU-install-20261125"; $i=Get-Item -LiteralPath $folder; if ($i.Attributes -band [IO.FileAttributes]::ReparsePoint) { throw "Unexpected stage link" }; foreach ($f in @("NFSU.ExOpts.v3.0.1.1337.zip","novisualrep-v11.zip")) { if (Test-Path -LiteralPath (Join-Path $folder $f)) { throw "Stage conflict: $f" } }'
enc=$(printf %s "$code" | iconv -f UTF-8 -t UTF-16LE | base64 -w0)
ssh "${opts[@]}" "$target" "powershell.exe -NoProfile -NonInteractive -EncodedCommand $enc"
scp "${opts[@]}" -- NFSU.ExOpts.v3.0.1.1337.zip novisualrep-v11.zip "$target:C:/Games/NFSU-install-20261125/"
