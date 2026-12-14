#!/usr/bin/env bash
# e3a1ea06 (pep12c-soid3) + mem0: одна переменная — MemoryMapLib.c ← work/dev/d1-mem0/MemoryMapLib.c (ee087782, принят 2026-11-05).
# Изолированная копия ~/Mu-Silicium на базе 4bd8ae83; рабочее дерево не меняется. Запуск: wsl -d Ubuntu-24.04 -- bash /mnt/c/elish-pc/work/dev/mem0-pep12c/build-mem0-pep12c.sh
# Шаг 1 — контрольная сборка без правки (сравнение с e3a1ea06), шаг 2 — с mem0. Основа — рецепт Codex modules-audit-20261115/build-mu-v41-elish.sh.
set -euo pipefail

ws=/mnt/c/elish-pc
src=~/Mu-Silicium
out=$ws/work/dev/mem0-pep12c/out
base=4bd8ae83bf37de41777f19e0777db70f59383a6d
baseline=$ws/data/xe/elish-gpu/next/img/Mu-elish-dcvs1-pep12c-soid3.img
dsdt=$ws/work/tasks/pep-h0-20261112/DSDT-h0on.aml
ssdt=$ws/work/dev/pep-gpu0-12comp/SSDT_pep12c.aml
mem0=$ws/work/dev/d1-mem0/MemoryMapLib.c
mml=Platforms/Xiaomi/elishPkg/Library/MemoryMapLib/MemoryMapLib.c
kona=Silicon/Qualcomm/KonaPkg/Library/AcpiTableUpdateLib/AcpiTableUpdate.c
acpi=Silicium-ACPI/Platforms/Xiaomi/elish
fv=Build/elishPkg/RELEASE_CLANGPDB/FV/Ffs/7E374E25-8E01-4FEE-87F2-390C23C606CDAcpiTables

# Гейты входа
[[ $(git -C "$src" rev-parse HEAD) == "$base" ]]
echo "e3a1ea06999b7d56e35f63cf3601c49d9c717968  $baseline" | sha1sum -c --status
cmp "$baseline" "$src/Mu-elish.img"
echo "ee08778213873fae6b08421e2007f8e380d4efcb  $mem0" | sha1sum -c --status
echo "2e6583f21004b6d33245c2dbd6431c03cdeff7ab  $src/$mml" | sha1sum -c --status   # в дереве .orig
mkdir -p "$out"

root=$(mktemp -d ~/elish-mem0.XXXXXXXX)
co=$root/Mu-Silicium
echo "Isolated build: $root"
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

build() {  # $1 = метка
    rm -rf Build Mu-elish.img
    if ! python3 build_uefi.py -d elish > "$root/build-$1.log" 2>&1; then
        tail -45 "$root/build-$1.log"; exit 1
    fi
    cp "$root/build-$1.log" "$out/build-$1.log"
}

# Шаг 1: контроль (без правки)
build control
cp Mu-elish.img "$out/Mu-elish-control-pep12c-soid3.img"
if cmp -s Mu-elish.img "$baseline"; then echo "CONTROL == e3a1ea06 (сборка воспроизводима)"; else echo "CONTROL != e3a1ea06: $(cmp -l Mu-elish.img "$baseline" | wc -l) байт"; fi

# Шаг 2: mem0
cp "$mem0" "$mml"
diff -u "$src/$mml" "$mml" > "$out/mem0-applied.diff" || true
build mem0
img=$out/Mu-elish-dcvs1-pep12c-soid3-mem0.img
cp Mu-elish.img "$img"
echo "MEM0 vs CONTROL: $(cmp -l "$out/Mu-elish-control-pep12c-soid3.img" "$img" | wc -l) байт различий"
sha1sum "$baseline" "$out/Mu-elish-control-pep12c-soid3.img" "$img" | tee "$out/sha1.txt"
echo "Build dir: $root"
