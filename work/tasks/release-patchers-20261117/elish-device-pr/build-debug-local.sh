#!/usr/bin/env bash
# Build the source export in an isolated checkout with local device inputs.
set -euo pipefail

bundle=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)
stock_tree=~/Mu-Silicium
upstream=https://github.com/Project-Silicium/Mu-Silicium.git
scratch=$(mktemp -d "${TMPDIR:-/tmp}/elish-bds.XXXXXXXX")
checkout=$scratch/Mu-Silicium
echo "Build directory: $scratch"
git clone --quiet --shared --no-checkout "$stock_tree" "$checkout"
git -C "$checkout" fetch --quiet --depth=1 "$upstream" refs/heads/main
git -C "$checkout" checkout --quiet --detach FETCH_HEAD
git -C "$checkout" rev-parse HEAD > "$bundle/debug-base.txt"

clone_submodules() {
    local original=$1 target=$2 revision path url
    git -C "$target" submodule init --quiet
    while read -r revision path; do
        if git -C "$original/$path" rev-parse --show-toplevel > /dev/null 2>&1; then
            git clone --quiet --shared --no-checkout "$original/$path" "$target/$path"
            if ! git -C "$target/$path" cat-file -e "$revision^{commit}" 2>/dev/null; then
                url=$(git -C "$original/$path" remote get-url origin)
                git -C "$target/$path" fetch --quiet --depth=1 "$url" "$revision"
            fi
            git -C "$target/$path" checkout --quiet --detach "$revision"
            clone_submodules "$original/$path" "$target/$path"
        else
            git -C "$target" submodule update --init --recursive --depth=1 -- "$path"
        fi
    done < <(git -C "$target" ls-tree -r HEAD | awk '$2 == "commit" {print $3, $4}')
}

clone_submodules "$stock_tree" "$checkout"
cd "$checkout"
cp -a "$bundle/source/Platforms/Xiaomi/elishPkg" Platforms/Xiaomi/
cp -a "$bundle/source/Resources/Configs/elish.toml" Resources/Configs/
cp "$stock_tree/Resources/DTBs/elish.dtb" Resources/DTBs/
cp -a "$stock_tree/Binaries/elish" Binaries/

source ~/venv/bin/activate
if ! python3 build_uefi.py -d elish -r DEBUG > "$scratch/build.log" 2>&1; then
    tail -55 "$scratch/build.log"
    exit 1
fi

cp Mu-elish.img "$bundle/Mu-elish-DEBUG.local.img"
(cd "$bundle" && sha256sum Mu-elish-DEBUG.local.img > debug-image.sha256)
echo "Build log: $scratch/build.log"
