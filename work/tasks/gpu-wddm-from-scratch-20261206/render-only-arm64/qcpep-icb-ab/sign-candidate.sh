set -eu
d=/mnt/c/elish-pc/work/tasks/gpu-wddm-from-scratch-20261206/render-only-arm64/qcpep-icb-ab
c=~/nvtbb-cert2
a=$d/qcpep8250-lpi-icb-names.unsigned.sys
b=$d/qcpep8250-lpi-icb-names.signed.sys
test ! -e "$b"
osslsigncode sign -certs "$c/chain.pem" -key "$c/leaf.key" -h sha256 -n qcpep8250 -in "$a" -out "$b"
osslsigncode verify -CAfile "$c/chain.pem" "$b" > "$d/signature-verify.log"
sha256sum "$b"
tail -n 5 "$d/signature-verify.log"
