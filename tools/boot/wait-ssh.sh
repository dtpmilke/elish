#!/usr/bin/env bash
# wait-ssh.sh - wait until tablet Windows answers over SSH; prints the working IP. Read-only (whoami).
set -u
for i in $(seq 1 40); do
  for ip in ${ELISH_IPS:-192.0.2.1 192.0.2.1 192.0.2.1}; do
    R=$(ssh -o HostKeyAlias=192.0.2.1 -o ConnectTimeout=4 -o BatchMode=yes -i /c/elish-pc/secrets/elish_ed25519 user@$ip whoami 2>/dev/null | tr -d '\r')
    if [ -n "$R" ]; then echo "SSH_UP ip=$ip who=$R t+$((i*6))s"; exit 0; fi
  done
  sleep 2
done
echo "SSH_TIMEOUT"
arp -a | tr -d '\r' | grep -a -i '88-52-eb' || echo "MAC 02:00:00:00:00:00 not in ARP"
exit 1
