set -eu
d=/mnt/c/elish-pc/work/tasks/gpu-wddm-from-scratch-20261206/render-only-arm64/qcpep-icb-ab
c=~/nvtbb-cert2
for variant in lpi merged; do
    a=$d/qcpep8250-$variant-boost-guard.unsigned.sys
    b=$d/qcpep8250-$variant-boost-guard.signed.sys
    test ! -e "$b"
    osslsigncode sign -certs "$c/chain.pem" -key "$c/leaf.key" -h sha256 -n qcpep8250 -in "$a" -out "$b"
    osslsigncode verify -CAfile "$c/chain.pem" "$b" > "$d/boost-guard-$variant-signature.log"
    sha256sum "$b"
done
