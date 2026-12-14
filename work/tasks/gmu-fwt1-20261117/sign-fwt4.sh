#!/usr/bin/env bash
set -euo pipefail
dir=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)
cert_dir=~/nvtbb-cert2
for variant in control journal; do
  src="$dir/fwt4-$variant/qcdxkm8250.unsigned.sys"
  dst="$dir/fwt4-$variant/qcdxkm8250.signed.sys"
  case "$variant" in
    control) expected=3c19554d91efbc64ad8d91d59a0b1bebb53057beba43ec18b765d6564eb0beea ;;
    journal) expected=25a46062f27aa4fd3a49c49b8f3c915ce95a4101bae3db48ba3586d831c02284 ;;
  esac
  echo "$expected  $src" | sha256sum -c -
  test ! -e "$dst"
  tmp=$(mktemp -d "$dir/.sign-fwt4.XXXXXXXX")
  trap 'rm -f -- "$tmp/driver.sys"; rmdir -- "$tmp"' EXIT
  osslsigncode sign -certs "$cert_dir/chain.pem" -key "$cert_dir/leaf.key" -h sha256 -n qcdxkm8250 -in "$src" -out "$tmp/driver.sys"
  osslsigncode verify -CAfile "$cert_dir/chain.pem" "$tmp/driver.sys"
  ln -- "$tmp/driver.sys" "$dst"
  rm -f -- "$tmp/driver.sys"
  rmdir -- "$tmp"
  trap - EXIT
  sha256sum "$dst"
  sha1sum "$dst"
done
