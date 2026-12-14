#!/usr/bin/env bash
set -euo pipefail

ws=/mnt/c/elish-pc
src=~/Mu-Silicium
out=$ws/work/dev/wifi-pcie-diag/uefi/out
base=4bd8ae83bf37de41777f19e0777db70f59383a6d
baseline=$ws/data/xe/elish-gpu/next/img/Mu-elish-dcvs1-pep12c-soid3.img
dsdt=$ws/work/tasks/pep-h0-20261112/DSDT-h0on.aml
ssdt=$ws/work/dev/pep-gpu0-12comp/SSDT_pep12c.aml
pcie=Platforms/Xiaomi/elishPkg/Drivers/PcieInitDxe/PcieInitDxe.c
mml=Platforms/Xiaomi/elishPkg/Library/MemoryMapLib/MemoryMapLib.c
kona=Silicon/Qualcomm/KonaPkg/Library/AcpiTableUpdateLib/AcpiTableUpdate.c
acpi=Silicium-ACPI/Platforms/Xiaomi/elish

# Input gates
[[ $(git -C "$src" rev-parse HEAD) == "$base" ]]
echo "e3a1ea06999b7d56e35f63cf3601c49d9c717968  $baseline" | sha1sum -c --status
echo "dd20bc307f831eff0db0515e70fdc0f5ea438693  $dsdt" | sha1sum -c --status
echo "64aa8a453fd716ff66693e92b55c51037e629133  $ssdt" | sha1sum -c --status
echo "b83b2ff32ee83e380ed0206941261749601f7d1d  $src/$pcie" | sha1sum -c --status
echo "2e6583f21004b6d33245c2dbd6431c03cdeff7ab  $src/$mml" | sha1sum -c --status
echo "All input SHA1 gates passed."

mkdir -p "$out"
root=$(mktemp -d ~/elish-bdfsid.XXXXXXXX)
co=$root/Mu-Silicium
echo "Isolated build dir: $root"

git clone --quiet --shared --no-checkout "$src" "$co"
cd "$co"
git checkout --quiet --detach "$base"

clone_submodules() {
    local original=$1 target=$2 path revision
    git -C "$target" submodule init --quiet
    while read -r path revision; do
        [[ $(git -C "$original/$path" rev-parse --show-toplevel) == "$original/$path" ]]
        git clone --quiet --shared --no-checkout "$original/$path" "$target/$path"
        git -C "$target/$path" checkout --quiet --detach "$revision"
        clone_submodules "$original/$path" "$target/$path"
    done < <(git -C "$target" ls-tree -r HEAD | awk '$2 == "commit" {print $4, $3}')
}
clone_submodules "$src" "$co"

cp -a "$src/Platforms/Xiaomi/elishPkg" Platforms/Xiaomi/
cp -a "$src/Resources/Configs/elish.toml" Resources/Configs/
cp -a "$src/Resources/DTBs/elish.dtb" Resources/DTBs/
cp -a "$src/Binaries/elish" Binaries/
cp -a "$src/$acpi" Silicium-ACPI/Platforms/Xiaomi/
cp "$src/$kona" "$kona"
cp "$dsdt" "$acpi/DSDT.aml"
cp "$ssdt" "$acpi/SSDT_ELSHGPU.aml"
if ! grep -q 'ASL|SSDT_ELSHGPU.aml' "$acpi/AcpiTables.inf"; then
    grep -q 'ASL|SSDT_ELSHIPCC.aml' "$acpi/AcpiTables.inf"
    sed -i '/ASL|SSDT_ELSHIPCC\.aml/a\  ASL|SSDT_ELSHGPU.aml' "$acpi/AcpiTables.inf"
fi

source ~/venv/bin/activate

build_img() {
    local tag=$1
    rm -rf Build Mu-elish.img
    if ! python3 build_uefi.py -d elish > "$root/build-$tag.log" 2>&1; then
        tail -45 "$root/build-$tag.log"
        exit 1
    fi
    cp "$root/build-$tag.log" "$out/build-$tag.log"
}

echo "Building control..."
build_img control
cp Mu-elish.img "$out/Mu-elish-control-pep12c-soid3.img"
mkdir -p "$root/ffs-control"
cp -a Build/elishPkg/RELEASE_CLANGPDB/FV/Ffs/. "$root/ffs-control/"

echo "Patching PcieInitDxe.c..."
python3 - "$pcie" <<'PY'
import sys
p = sys.argv[1]
txt = open(p, 'r', encoding='utf-8').read()
target = "  S(PARF + 0x1a8, 1u << 31);\n"
add = (
    "  S(PARF + 0x1a8, 1u << 31);\n"
    "  W(PARF + 0x1ac, 0);\n"
    "  for (i = 0; i < 256; i++) W(PARF + 0x2000 + 4 * i, 0);\n"
    "  W(PARF + 0x2000 + 4 * 0x15, (0x0100u << 16) | (1u << 8));\n"
)
assert txt.count(target) == 1, f"expected 1 match, got {txt.count(target)}"
open(p, 'w', encoding='utf-8').write(txt.replace(target, add, 1))
PY

diff -u "$src/$pcie" "$pcie" > "$out/PcieInitDxe-bdfsid.diff" || true
cat "$out/PcieInitDxe-bdfsid.diff"
[[ -s "$out/PcieInitDxe-bdfsid.diff" ]]

echo "Building bdfsid..."
build_img bdfsid
img="$out/Mu-elish-dcvs1-pep12c-soid3-bdfsid.img"
cp Mu-elish.img "$img"
sha1sum "$baseline" "$out/Mu-elish-control-pep12c-soid3.img" "$img" | tee "$out/sha1.txt"

echo "Verifying FFS diffs..."
A="$root/ffs-control"
B="$co/Build/elishPkg/RELEASE_CLANGPDB/FV/Ffs"
(cd "$A" && find . -type f \( -name '*.pe32' -o -name '*.raw' -o -name '*.efi' -o -name '*.te' \) | sort > "$root/fa")
(cd "$B" && find . -type f \( -name '*.pe32' -o -name '*.raw' -o -name '*.efi' -o -name '*.te' \) | sort > "$root/fb")
only_a=$(comm -23 "$root/fa" "$root/fb" | wc -l)
only_b=$(comm -13 "$root/fa" "$root/fb" | wc -l)
common=$(comm -12 "$root/fa" "$root/fb" | wc -l)
echo "FFS modules: onlyA=$only_a onlyB=$only_b common=$common"
[[ "$only_a" -eq 0 && "$only_b" -eq 0 ]]

diffs=$(comm -12 "$root/fa" "$root/fb" | while read -r f; do
    if ! cmp -s "$A/$f" "$B/$f"; then
        echo "$f ($(cmp -l "$A/$f" "$B/$f" 2>/dev/null | wc -l) bytes)"
    fi
done)
echo "Changed FFS files:"
echo "$diffs"

# Assert only PcieInitDxe (and optionally SmBiosTableDxe timestamp) changed
bad=$(echo "$diffs" | grep -vE 'PcieInitDxe|SmBiosTableDxe' || true)
if [[ -n "$bad" ]]; then
    echo "ERROR: Unexpected FFS diffs: $bad"
    exit 1
fi
if ! echo "$diffs" | grep -q 'PcieInitDxe'; then
    echo "ERROR: PcieInitDxe did not change in FFS!"
    exit 1
fi
echo "FFS_VERIFIED_OK"
