#!/usr/bin/env bash
# Build the v4.1 candidate in a new WSL directory using the installed toolchain.
set -euo pipefail

workspace=/mnt/c/elish-pc
source_tree=~/Mu-Silicium
output_dir=$workspace/work/tasks/modules-audit-20261115/mu-v41-local
base=4bd8ae83bf37de41777f19e0777db70f59383a6d
upstream=6b3d90b79e191e08171bfedd3980234a7e49d340
baseline=$workspace/data/xe/elish-gpu/next/img/Mu-elish-dcvs1-pep12c-soid3.img
dsdt=$workspace/work/tasks/pep-h0-20261112/DSDT-h0on.aml
ssdt=$workspace/work/dev/pep-gpu0-12comp/SSDT_pep12c.aml
kona_patch=Silicon/Qualcomm/KonaPkg/Library/AcpiTableUpdateLib/AcpiTableUpdate.c
acpi=Silicium-ACPI/Platforms/Xiaomi/elish
fv=Build/elishPkg/RELEASE_CLANGPDB/FV/Ffs/7E374E25-8E01-4FEE-87F2-390C23C606CDAcpiTables

[[ $(git -C "$source_tree" rev-parse HEAD) == "$base" ]]
[[ $(git -C "$source_tree" rev-parse v4.1) == "$upstream" ]]
printf '%s  %s\n' e3a1ea06999b7d56e35f63cf3601c49d9c717968 "$baseline" | sha1sum -c --status
cmp "$baseline" "$source_tree/Mu-elish.img"
git -C "$source_tree" diff --quiet "$base" "$upstream" -- "$kona_patch"

build_root=$(mktemp -d ~/elish-v41.XXXXXXXX)
checkout=$build_root/Mu-Silicium
echo "Isolated build: $build_root"
mkdir -p "$output_dir"
git clone --quiet --shared --no-checkout "$source_tree" "$checkout"
cd "$checkout"
git checkout --quiet --detach "$upstream"
git submodule init

# Reuse exact gitlinks from the local repositories, including nested dependencies.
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
cp "$dsdt" "$acpi/DSDT.aml"
cp "$ssdt" "$acpi/SSDT_ELSHGPU.aml"
if ! grep -q 'ASL|SSDT_ELSHGPU.aml' "$acpi/AcpiTables.inf"; then
    grep -q 'ASL|SSDT_ELSHIPCC.aml' "$acpi/AcpiTables.inf"
    sed -i '/ASL|SSDT_ELSHIPCC\.aml/a\  ASL|SSDT_ELSHGPU.aml' "$acpi/AcpiTables.inf"
fi

{
    printf 'baseline=%s\ncandidate=%s\n' "$base" "$upstream"
    git diff --stat "$base" "$upstream"
    git submodule status
    sha256sum "$baseline" "$dsdt" "$ssdt" "$kona_patch"
    find Platforms/Xiaomi/elishPkg Binaries/elish "$acpi" -type f \
        ! -name '*.bak*' ! -name '*.orig' ! -path '*/__pycache__/*' -print0 \
        | sort -z | xargs -0 sha256sum
    sha256sum Resources/Configs/elish.toml Resources/DTBs/elish.dtb
} > "$output_dir/inputs.txt"

source ~/venv/bin/activate
if ! python3 build_uefi.py -d elish > "$build_root/build.log" 2>&1; then
    tail -45 "$build_root/build.log"
    exit 1
fi

python3 - "$source_tree/$fv" "$fv" "$dsdt" "$ssdt" <<'PY' > "$output_dir/acpi.txt"
from hashlib import sha256
from pathlib import Path
import sys

def tables(directory):
    return [path.read_bytes()[4:] for path in sorted(Path(directory).glob('*SEC2.*.raw'))]

baseline, candidate = (tables(directory) for directory in sys.argv[1:3])
assert baseline, 'No ACPI sections found in the baseline build'
assert sorted(baseline) == sorted(candidate), 'Candidate ACPI sections differ from the baseline'
for infile in sys.argv[3:]:
    expected = Path(infile).read_bytes()
    assert candidate.count(expected) == 1, f'Missing or duplicated table: {Path(infile).name}'
for table in candidate:
    oem_id = table[16:24].decode().strip('\x00 ') or '-'
    print(table[:4].decode(), oem_id, sha256(table).hexdigest())
PY

image=$output_dir/Mu-elish-v4.1-pep12c-soid3.img
cp Mu-elish.img "$image"
sha256sum "$image" > "$output_dir/image.sha256"
sha1sum "$image"
echo "Verified ACPI tables: $(wc -l < "$output_dir/acpi.txt")"
echo "Build log: $build_root/build.log"
