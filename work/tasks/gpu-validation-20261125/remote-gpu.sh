#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
opts=(-o HostKeyAlias=192.0.2.1 -o StrictHostKeyChecking=yes -o BatchMode=yes -o ConnectTimeout=4 -o ServerAliveInterval=10 -i /c/elish-pc/secrets/elish_ed25519)
stage=C:/Games/GPU-validation-20261125
for ip in 192.0.2.1 192.0.2.1 192.0.2.1; do
    host=$(ssh -q "${opts[@]}" "user@$ip" whoami) || continue
    if [[ ${host,,} == *'REDACTED\user'* ]]; then target=user@$ip; break; fi
done
: "${target:?No verified tablet}"
psrun() {
    local b64
    b64=$(iconv -f UTF-8 -t UTF-16LE | base64 -w0)
    ssh "${opts[@]}" "$target" "powershell.exe -NoProfile -EncodedCommand $b64"
}
case ${1-} in
    inventory)
        printf '%s\n' 'New-Item -ItemType Directory -Path C:\Games\GPU-validation-20261125 -Force | Out-Null' | psrun
        psrun < inventory.ps1
        scp "${opts[@]}" "$target:$stage/inventory.txt" "$target:$stage/flatout-fl11-*.evtx" ./
        ;;
    d3d9)
        scp "${opts[@]}" d3d9-run.ps1 d3d9-dispatch.ps1 d3d9on12-x86.exe "$target:$stage/"
        rc=0
        psrun < d3d9-dispatch.ps1 || rc=$?
        mkdir -p d3d9on12-r2
        scp "${opts[@]}" "$target:$stage/d3d9on12-r2/*" d3d9on12-r2/
        exit "$rc"
        ;;
    wrapped)
        psrun < setup-dgvoodoo.ps1 | tee wrapped-setup.log
        scp "${opts[@]}" d3d9-run.ps1 d3d9-dispatch.ps1 "$target:$stage/"
        scp "${opts[@]}" d3d9wrapped-x86.exe "$target:$stage/dgvoodoo-stage/"
        rc=0
        printf '%s\n' '& ([scriptblock]::Create((Get-Content -LiteralPath C:\Games\GPU-validation-20261125\d3d9-dispatch.ps1 -Raw))) -Wrapped' | psrun || rc=$?
        mkdir -p dgvoodoo-control
        scp "${opts[@]}" "$target:$stage/dgvoodoo-control/*" dgvoodoo-control/
        exit "$rc"
        ;;
    wrappedpresent)
        scp "${opts[@]}" d3d9-run.ps1 d3d9-dispatch.ps1 "$target:$stage/"
        scp "${opts[@]}" d3d9wrapped-present-x86.exe "$target:$stage/dgvoodoo-stage/"
        rc=0
        printf '%s\n' '& ([scriptblock]::Create((Get-Content -LiteralPath C:\Games\GPU-validation-20261125\d3d9-dispatch.ps1 -Raw))) -PresentOnly' | psrun || rc=$?
        mkdir -p dgvoodoo-present
        scp "${opts[@]}" "$target:$stage/dgvoodoo-present/*" dgvoodoo-present/
        exit "$rc"
        ;;
    bench|visible)
        [[ ${2-} =~ ^(arm64|x86)$ ]]
        if [[ $2 == arm64 ]]; then
            source=../codex-gpu-20261114
        else
            source=.
        fi
        scp "${opts[@]}" bench.ps1 bench-dispatch.ps1 "$source/d3d11-draw-$2.exe" "$source/d3d11-present-$2.exe" "$target:$stage/"
        tag=$2 args=''
        if [[ $1 == visible ]]; then tag="$2-visible" args='-Visible'; fi
        printf '& ([scriptblock]::Create((Get-Content -LiteralPath C:\\Games\\GPU-validation-20261125\\bench-dispatch.ps1 -Raw))) -Arch "%s" %s\n' "$2" "$args" | psrun
        mkdir -p "$tag"
        scp "${opts[@]}" "$target:$stage/$tag/*" "$tag/"
        ;;
    *) exit 2;;
esac
