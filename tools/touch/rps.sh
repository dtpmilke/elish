#!/bin/bash
# usage: rps.sh '<powershell code>'
enc=$(printf '%s' "$1" | iconv -f UTF-8 -t UTF-16LE | base64 -w0)
ssh -o BatchMode=yes -o HostKeyAlias=192.0.2.1 -i ~/.ssh/elish_ed25519 user@192.0.2.1 "powershell -NoProfile -EncodedCommand $enc" 2>/dev/null
