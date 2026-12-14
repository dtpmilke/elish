#!/usr/bin/env bash
set -euo pipefail
dir=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)
src="$dir/qcdxkm8250-s4a-fwt3-control.unsigned.sys"
dst="$dir/qcdxkm8250-s4a-fwt3-control.sys"
cert_dir=~/nvtbb-cert2
echo "ccee343ff9ce132ba10bf90fee759e980facb0135c3a063d1c2ea0818bc04f87  $src" | sha256sum -c -
test ! -e "$dst"
tmp=$(mktemp -d "$dir/.sign.XXXXXXXX")
trap 'rm -f -- "$tmp/control.sys"; rmdir -- "$tmp"' EXIT
osslsigncode sign -certs "$cert_dir/chain.pem" -key "$cert_dir/leaf.key" -h sha256 -n qcdxkm8250 -in "$src" -out "$tmp/control.sys"
osslsigncode verify -CAfile "$cert_dir/chain.pem" "$tmp/control.sys"
ln -- "$tmp/control.sys" "$dst"
sha256sum "$dst"
sha1sum "$dst"
