#!/bin/bash
set -e
C=~/nvtbb-cert2; [ -f $C/leaf.key ] || C=/mnt/c/elish-pc/secrets/nvtbb-cert2
IN=/mnt/c/elish-pc/work/dev/p2f/qcdxkm8250-s4a-p2f.unsigned.sys
OUT=/mnt/c/elish-pc/work/dev/signed/qcdxkm8250-p2f.sys
rm -f "$OUT"
osslsigncode sign -certs $C/chain.pem -key $C/leaf.key -h sha256 -n qcdxkm8250 -in "$IN" -out "$OUT" >/dev/null
osslsigncode verify -CAfile $C/chain.pem "$OUT" | grep -E "Signature verification|Message digest|Calculated"
sha1sum "$OUT"
