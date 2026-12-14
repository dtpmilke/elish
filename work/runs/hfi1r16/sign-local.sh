#!/usr/bin/env bash
# Sign the verified local r16 image with the existing elish test certificate.
set -euo pipefail
dir=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/candidate" && pwd)
src="$dir/qcdxkm8250.unsigned.sys"
dst="$dir/qcdxkm8250.signed.sys"
printf '%s  %s\n' 841a4c3f43841db1bc83c6f9c861e1b7a86a12e357861267b70dd6e634d07959 "$src" | sha256sum -c -
chain=~/nvtbb-cert2/chain.pem
if [[ ! -f "$dst" ]]; then
    scratch=$(mktemp -d "$dir/.sign.XXXXXXXX")
    trap 'rm -f -- "$scratch/driver.sys"; rmdir -- "$scratch"' EXIT
    osslsigncode sign -certs "$chain" -key ~/nvtbb-cert2/leaf.key -h sha256 -n qcdxkm8250 -in "$src" -out "$scratch/driver.sys"
    osslsigncode verify -CAfile "$chain" "$scratch/driver.sys" >/dev/null
    ln -- "$scratch/driver.sys" "$dst"
fi
osslsigncode verify -CAfile "$chain" "$dst" | tee "$dir/signature-verification.txt"
