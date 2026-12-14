#!/usr/bin/env bash
set -euo pipefail

name='Need for Speed - Underground (USA) (En,Fr,De,Es,It,Nl,Sv,Zh,Ko)'
source="/c/Users/localuser/Downloads/$name"
target='user@192.0.2.1'
opts=(-o HostKeyAlias=192.0.2.1 -o StrictHostKeyChecking=yes -o BatchMode=yes -o ConnectTimeout=6 -i /c/elish-pc/secrets/elish_ed25519)

[[ -d "$source" ]]
gate='$ErrorActionPreference="Stop"; if ($env:COMPUTERNAME -ne "REDACTED") { exit 10 }; if (-not (Test-Path -LiteralPath "C:\Games" -PathType Container)) { exit 11 }; if (Test-Path -LiteralPath "C:\Games\Need for Speed - Underground (USA) (En,Fr,De,Es,It,Nl,Sv,Zh,Ko)") { exit 12 }'
gate64=$(printf %s "$gate" | iconv -f UTF-8 -t UTF-16LE | base64 -w0)
ssh "${opts[@]}" "$target" "powershell.exe -NoProfile -NonInteractive -EncodedCommand $gate64"
scp "${opts[@]}" -r -- "$source" "$target:C:/Games/"

code=$(iconv -f UTF-8 -t UTF-16LE "$(dirname "$0")/verify-copy.ps1" | base64 -w0)
ssh "${opts[@]}" "$target" "powershell.exe -NoProfile -NonInteractive -EncodedCommand $code"
