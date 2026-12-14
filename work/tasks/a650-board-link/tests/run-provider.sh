#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
out=$(mktemp -d)
trap 'rm -rf "$out"' EXIT
# Only the WDK dependency is substituted in the temporary translation unit.
cp src/elish_board_provider.{c,h} "$out/"
python3 tests/provider-host/slices.py "$out/consumer.inc"
flags=(-std=c11 -D_XOPEN_SOURCE=700 -Wall -Wextra -Werror -pthread -Itests/provider-host -Isrc)
for mode in normal sanitized; do
    extra=(-O2)
    if [[ "$mode" == sanitized ]]; then
        extra=(-O1 -g -fsanitize=address,undefined -fno-sanitize-recover=all -fno-omit-frame-pointer -no-pie)
    fi
    echo "$mode"
    for t in test_a6xx_hw test_pnp test_hfi_five; do
        gcc "${flags[@]}" "${extra[@]}" "tests/$t.c" src/a6xx_hw.c src/a6xx_pnp.c -o "$out/$t"
        "$out/$t"
    done
    gcc -I"$out" "${flags[@]}" "${extra[@]}" "$out/elish_board_provider.c" \
        tests/provider-host/provider_test.c src/ddr_owner.c src/rpmh_boot.c -o "$out/provider"
    "$out/provider"
done
