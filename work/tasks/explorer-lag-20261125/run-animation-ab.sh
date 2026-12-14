#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
target='user@192.0.2.1'
opts=(-o HostKeyAlias=192.0.2.1 -o StrictHostKeyChecking=yes -o BatchMode=yes -o ConnectTimeout=6 -i /c/elish-pc/secrets/elish_ed25519)
variant=''
case ${1:-} in
    '') ;;
    --drive-focus) variant='-driven' ;;
    *) exit 2 ;;
esac
file="elish-explorer-animation-ab$variant-20261125.etl"
[[ ! -e "$file" && ! -e "$file.partial" ]]
tag="elish-ab-script-$(date +%Y%m%d%H%M%S)-$RANDOM.ps1"
scp "${opts[@]}" -- animation-ab.ps1 "$target:C:/Games/$tag"
code='$ErrorActionPreference="Stop"; $ProgressPreference="SilentlyContinue"; [Console]::OutputEncoding=[Text.Encoding]::UTF8; $p="C:\Games\__TAG__"; $f=__FOCUS__; try { $main=[scriptblock]::Create((Get-Content -LiteralPath $p -Raw -Encoding UTF8)); if ($f) { & $main -FocusScript $f } else { & $main } } finally { Remove-Item -LiteralPath $p; if ($f) { Remove-Item -LiteralPath $f } }'
focus='$null'
if [[ -n $variant ]]; then
    focus_tag="elish-ab-focus-$(date +%Y%m%d%H%M%S)-$RANDOM.ps1"
    scp "${opts[@]}" -- focus-probe.ps1 "$target:C:/Games/$focus_tag"
    focus="\"C:\\Games\\$focus_tag\""
fi
code=${code/__TAG__/$tag}
code=${code/__FOCUS__/$focus}
encoded=$(printf %s "$code" | iconv -f UTF-8 -t UTF-16LE | base64 -w0)
result=$(ssh "${opts[@]}" "$target" "powershell.exe -NoProfile -NonInteractive -EncodedCommand $encoded")
printf '%s\n' "$result" | tee "animation-ab$variant-run.log"
result=${result//$'\r'/}
[[ $result =~ TRACE_SHA256=([0-9A-F]{64}) ]]
expected=${BASH_REMATCH[1],,}
scp "${opts[@]}" "$target:C:/Games/$file" "$file.partial"
actual=$(sha256sum "$file.partial")
[[ ${actual%% *} == "$expected" ]]
mv -- "$file.partial" "$file"
printf 'TRACE_LOCAL_OK sha256=%s\n' "$expected"
