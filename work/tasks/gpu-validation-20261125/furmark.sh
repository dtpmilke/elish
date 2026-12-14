#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
opts=(-o HostKeyAlias=192.0.2.1 -o StrictHostKeyChecking=yes -o BatchMode=yes -o ConnectTimeout=4 -o ServerAliveInterval=10 -i /c/elish-pc/secrets/elish_ed25519)
stage=C:/Games/GPU-validation-20261125
src=furmark-package/FurMark_win32
for ip in 192.0.2.1 192.0.2.1 192.0.2.1; do
    host=$(ssh -q "${opts[@]}" "user@$ip" whoami) || continue
    if [[ ${host,,} == *'REDACTED\user'* ]]; then target=user@$ip; break; fi
done
: "${target:?No verified tablet}"
psrun() {
    local b64
    b64=$({ printf '%s\n' '$ProgressPreference="SilentlyContinue"'; cat; } | iconv -f UTF-8 -t UTF-16LE | base64 -w0)
    ssh "${opts[@]}" "$target" "powershell.exe -NoProfile -EncodedCommand $b64"
}
mode=${1-}
[[ $mode =~ ^(caps|gl|vk)$ ]]
if [[ $mode == caps ]]; then
    printf '%s\n' 'New-Item -ItemType Directory -Path C:\Games\GPU-validation-20261125\furmark,C:\Games\GPU-validation-20261125\furmark\plugins | Out-Null' | psrun
    scp "${opts[@]}" furmark.ps1 furmark-dispatch.ps1 "$target:$stage/"
    scp -r "${opts[@]}" "$src/furmark.exe" "$src/g.dz" "$src/gui.gxl" "$src/gxc_x32.dll" "$src/gxl_x32.dll" "$src/gpumagick_sdk_x32.dll" "$src/init0.xml" "$src/conf.xml" "$src/settings.lua" "$src/libs" "$target:$stage/furmark/"
    scp "${opts[@]}" "$src/plugins/plugin_gxc_vulkan2_x32.dll" "$target:$stage/furmark/plugins/"
fi
printf '& ([scriptblock]::Create((Get-Content -Raw -LiteralPath C:\\Games\\GPU-validation-20261125\\furmark-dispatch.ps1))) -Mode "%s"\n' "$mode" | psrun
mkdir -p "furmark-$mode"
scp "${opts[@]}" "$target:$stage/furmark-$mode/*" "furmark-$mode/"
