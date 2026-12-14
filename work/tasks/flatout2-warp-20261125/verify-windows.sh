#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
exec > >(tee verify-windows.log) 2>&1
printf 'Host time: %s\n' "$(date -Iseconds)"
result=$(bash ../../../tools/boot/wait-ssh.sh)
printf '%s\n' "$result"
[[ $result =~ ^SSH_UP\ ip=([0-9.]+)\   ]]
ip=${BASH_REMATCH[1]}
encoded=$(iconv -f UTF-8 -t UTF-16LE probe-windows.ps1 | base64 -w0)
printf '%s\n' "ssh (HostKeyAlias=192.0.2.1) user@$ip powershell.exe -NoProfile -EncodedCommand <probe-windows.ps1>"
ssh -o HostKeyAlias=192.0.2.1 -o StrictHostKeyChecking=yes -o BatchMode=yes \
    -o ConnectTimeout=4 -i /c/elish-pc/secrets/elish_ed25519 "user@$ip" \
    "powershell.exe -NoProfile -EncodedCommand $encoded"
