#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
target='user@192.0.2.1'
opts=(-o HostKeyAlias=192.0.2.1 -o StrictHostKeyChecking=yes -o BatchMode=yes -o ConnectTimeout=6 -i /c/elish-pc/secrets/elish_ed25519)
artifact='elish-explorer-focus-20261125.etl'
[[ ! -e "$artifact" && ! -e "$artifact.partial" ]]
code=$(iconv -f UTF-8 -t UTF-16LE record-focus-trace.ps1 | base64 -w0)
result=$(ssh "${opts[@]}" "$target" "powershell.exe -NoProfile -NonInteractive -EncodedCommand $code")
printf '%s\n' "$result"
result=${result//$'\r'/}
[[ $result =~ TRACE_SHA256=([0-9A-F]{64}) ]]
expected=${BASH_REMATCH[1],,}
scp "${opts[@]}" "$target:C:/Games/$artifact" "$artifact.partial"
actual=$(sha256sum "$artifact.partial")
[[ ${actual%% *} == "$expected" ]]
mv -- "$artifact.partial" "$artifact"
printf 'TRACE_LOCAL_OK sha256=%s\n' "$expected"
