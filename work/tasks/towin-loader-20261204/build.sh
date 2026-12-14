#!/usr/bin/env bash
set -euo pipefail

cd -- "$(dirname -- "${BASH_SOURCE[0]}")"
mkdir -p out

common=(-std=c11 -O2 -Wall -Wextra -Werror -Wpedantic)
clang "${common[@]}" -fsanitize=address,undefined boot_once.c test_boot_once.c -o out/test-boot-once
./out/test-boot-once

clang --target=aarch64-none-elf "${common[@]}" -ffreestanding -mgeneral-regs-only -fno-stack-protector -c boot_once.c -o out/boot_once.o
clang --target=aarch64-none-elf -c handoff.S -o out/handoff.o
llvm-objcopy --only-section=.text -O binary out/handoff.o out/handoff.text
ld.lld -r --build-id=none out/boot_once.o out/handoff.o -o out/elish-boot-once-arm64.o
llvm-readelf -h out/elish-boot-once-arm64.o | awk '/Class:|Type:|Machine:/'
llvm-nm out/elish-boot-once-arm64.o
llvm-objdump --no-show-raw-insn --disassemble-symbols=elish_tail_enter_bdfsid out/elish-boot-once-arm64.o
test -z "$(llvm-nm --undefined-only out/elish-boot-once-arm64.o)"
