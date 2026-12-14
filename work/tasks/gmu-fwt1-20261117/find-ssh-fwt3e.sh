#!/usr/bin/env bash
set -u
for ip in 192.0.2.1 192.0.2.1 192.0.2.1; do
  if ssh -o HostKeyAlias=192.0.2.1 -o ConnectTimeout=4 -o BatchMode=yes -i C:/elish-pc/secrets/elish_ed25519 "user@$ip" whoami; then
    echo "SSH_UP ip=$ip"
    exit 0
  fi
done
exit 1
