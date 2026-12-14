#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
target='user@192.0.2.1'
opts=(-o HostKeyAlias=192.0.2.1 -o StrictHostKeyChecking=yes -o BatchMode=yes -o ConnectTimeout=6 -i /c/elish-pc/secrets/elish_ed25519)
mode=${1:-Apply}
[[ $mode == Apply || $mode == Rollback ]]
tag="elish-transparency-script-$(date +%Y%m%d%H%M%S)-$RANDOM.ps1"
scp "${opts[@]}" -- transparency-workaround.ps1 "$target:C:/Games/$tag"
code='$ErrorActionPreference="Stop"; $ProgressPreference="SilentlyContinue"; [Console]::OutputEncoding=[Text.Encoding]::UTF8; $p="C:\Games\__TAG__"; try { & ([scriptblock]::Create((Get-Content -LiteralPath $p -Raw -Encoding UTF8))) -Mode __MODE__ } finally { Remove-Item -LiteralPath $p }'
code=${code/__TAG__/$tag}
code=${code/__MODE__/$mode}
encoded=$(printf %s "$code" | iconv -f UTF-8 -t UTF-16LE | base64 -w0)
ssh "${opts[@]}" "$target" "powershell.exe -NoProfile -NonInteractive -EncodedCommand $encoded"
