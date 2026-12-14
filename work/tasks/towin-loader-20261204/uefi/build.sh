#!/usr/bin/env bash
set -euo pipefail

task_dir="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
mdepkg="${1:-$HOME/Mu-Silicium/Mu_Basecore/MdePkg}"
out="$task_dir/out"
mkdir -p "$out"

flags=(
    --target=aarch64-pc-windows-msvc -ffreestanding -fshort-wchar
    -fno-builtin -fno-stack-protector -mstrict-align -mgeneral-regs-only
    -Oz -Wall -Wextra -Werror
    -I "$mdepkg/Include" -I "$mdepkg/Include/AArch64"
)
for source in check hash; do
    clang "${flags[@]}" -c "$task_dir/$source.c" -o "$out/$source.obj"
done
lld-link /machine:arm64 /subsystem:efi_application /entry:UefiMain /nodefaultlib \
    /fixed:no /timestamp:0 /out:"$out/elish-boot-b-check.efi" "$out/check.obj" "$out/hash.obj"

llvm-readobj --file-headers --coff-imports --coff-basereloc "$out/elish-boot-b-check.efi"

fixture="${2:-$task_dir/../../../dev/wifi-pcie-diag/uefi/out/Mu-elish-dcvs1-pep12c-soid3-bdfsid.img}"
clang -fshort-wchar -Wall -Wextra -Werror -O2 \
    -I "$mdepkg/Include" -I "$mdepkg/Include/X64" \
    "$task_dir/check.c" "$task_dir/hash.c" "$task_dir/test.c" -o "$out/test"
"$out/test" "$fixture"
