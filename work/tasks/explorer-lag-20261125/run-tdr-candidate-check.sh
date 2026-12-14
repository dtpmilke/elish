#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
target='user@192.0.2.1'
opts=(-o HostKeyAlias=192.0.2.1 -o StrictHostKeyChecking=yes -o BatchMode=yes -o ConnectTimeout=6 -i /c/elish-pc/secrets/elish_ed25519)
encoded=$(
    {
        printf '%s\n' '& {'
        cat tdr-latency-candidate.ps1
        printf '%s\n' '' '} -Mode Check'
    } | iconv -f UTF-8 -t UTF-16LE | base64 -w0
)
[[ ${#encoded} -lt 8000 ]]
ssh "${opts[@]}" "$target" "powershell.exe -NoProfile -NonInteractive -EncodedCommand $encoded"
