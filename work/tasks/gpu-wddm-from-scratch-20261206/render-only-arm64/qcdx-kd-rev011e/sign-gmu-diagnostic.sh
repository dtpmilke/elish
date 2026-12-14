set -eu
d=/mnt/c/elish-pc/work/tasks/gpu-wddm-from-scratch-20261206/render-only-arm64/qcdx-kd-rev011e
c=~/nvtbb-cert2
a=$d/qcdx-gmu-diagnostic.unsigned.sys
b=$d/qcdx-gmu-diagnostic.signed.sys
test ! -e "$b"
osslsigncode sign -certs "$c/chain.pem" -key "$c/leaf.key" -h sha256 -n qcdxkm8250 -in "$a" -out "$b"
osslsigncode verify -CAfile "$c/chain.pem" "$b" > "$d/qcdx-gmu-signature.log"
tail -n 5 "$d/qcdx-gmu-signature.log"
