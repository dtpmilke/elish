#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
target='user@192.0.2.1'
opts=(-o HostKeyAlias=192.0.2.1 -o StrictHostKeyChecking=yes -o BatchMode=yes -o ConnectTimeout=6 -i /c/elish-pc/secrets/elish_ed25519)
gate='$ErrorActionPreference="Stop"; if ($env:COMPUTERNAME -ne "REDACTED") { throw "Wrong host" }; if (([IO.DriveInfo]::new("C")).TotalFreeSpace -lt 8GB) { throw "Not enough space" }; $p="C:\Games\NFSU-install-20261125"; if (Test-Path -LiteralPath $p) { throw "Stage already exists" }; New-Item -ItemType Directory -Path $p | Out-Null'
gate64=$(printf %s "$gate" | iconv -f UTF-8 -t UTF-16LE | base64 -w0)
ssh "${opts[@]}" "$target" "powershell.exe -NoProfile -NonInteractive -EncodedCommand $gate64"
scp "${opts[@]}" -- nfsu-disc1-install.iso nfsu-disc2-install.iso NFSUnderground.WidescreenFix.zip "$target:C:/Games/NFSU-install-20261125/"
echo 'NFSU_STAGE_COPIED'
