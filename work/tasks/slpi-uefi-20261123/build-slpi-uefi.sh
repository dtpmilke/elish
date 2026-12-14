#!/usr/bin/env bash
set -euo pipefail

workspace=/mnt/c/elish-pc
source_tree=~/Mu-Silicium
output_dir=$workspace/work/tasks/slpi-uefi-20261123
base=4bd8ae83bf37de41777f19e0777db70f59383a6d
baseline=$workspace/data/xe/elish-gpu/next/img/Mu-elish-dcvs1-pep12c-soid3.img
dsdt=$output_dir/DSDT-h0on-slpi-noarpc.aml
ssdt=$workspace/work/dev/pep-gpu0-12comp/SSDT_pep12c.aml
kona_patch=Silicon/Qualcomm/KonaPkg/Library/AcpiTableUpdateLib/AcpiTableUpdate.c
acpi=Silicium-ACPI/Platforms/Xiaomi/elish

echo "[1/6] Verifying inputs..."
[[ $(git -C "$source_tree" rev-parse HEAD) == "$base" ]]
printf '%s  %s\n' e3a1ea06999b7d56e35f63cf3601c49d9c717968 "$baseline" | sha1sum -c --status

build_root=$(mktemp -d ~/elish-slpi-uefi.XXXXXXXX)
checkout=$build_root/Mu-Silicium
echo "Isolated build root: $build_root"

echo "[2/6] Setting up isolated tree..."
git clone --quiet --shared --no-checkout "$source_tree" "$checkout"
cd "$checkout"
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
clone_submodules "$source_tree" "$checkout"

cp -a "$source_tree/Platforms/Xiaomi/elishPkg" Platforms/Xiaomi/
cp -a "$source_tree/Resources/Configs/elish.toml" Resources/Configs/
cp -a "$source_tree/Resources/DTBs/elish.dtb" Resources/DTBs/
cp -a "$source_tree/Binaries/elish" Binaries/
cp -a "$source_tree/$acpi" Silicium-ACPI/Platforms/Xiaomi/
cp "$source_tree/$kona_patch" "$kona_patch"

echo "[3/6] Injecting DSDT (SCSS._STA=0x0F, no ARPC dep) and SSDT_pep12c..."
cp "$dsdt" "$acpi/DSDT.aml"
cp "$ssdt" "$acpi/SSDT_ELSHGPU.aml"
if ! grep -q 'ASL|SSDT_ELSHGPU.aml' "$acpi/AcpiTables.inf"; then
    grep -q 'ASL|SSDT_ELSHIPCC.aml' "$acpi/AcpiTables.inf"
    sed -i '/ASL|SSDT_ELSHIPCC\.aml/a\  ASL|SSDT_ELSHGPU.aml' "$acpi/AcpiTables.inf"
fi

echo "[4/6] Building UEFI..."
source ~/venv/bin/activate
if ! python3 build_uefi.py -d elish > "$build_root/build.log" 2>&1; then
    tail -45 "$build_root/build.log"
    exit 1
fi

echo "[5/6] Copying output image..."
out_img=$output_dir/Mu-elish-pep12c-soid3-slpi-noarpc.img
cp Mu-elish.img "$out_img"
cp "$build_root/build.log" "$output_dir/build.log"

echo "[6/6] Verifying image..."
sha1sum "$baseline" "$out_img" | tee "$output_dir/sha1.txt"
echo "Diff count vs baseline:"
cmp -l "$baseline" "$out_img" | wc -l

echo "Build successful: $out_img"
