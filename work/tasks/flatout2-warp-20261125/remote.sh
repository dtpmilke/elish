#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
remote=C:/Games/FO2-warp-20261125
opts=(-o HostKeyAlias=192.0.2.1 -o StrictHostKeyChecking=yes -o BatchMode=yes -o ConnectTimeout=4 -o ServerAliveInterval=10 -o ServerAliveCountMax=3 -i /c/elish-pc/secrets/elish_ed25519)
find_tablet() {
    local ip who
    for ip in 192.0.2.1 192.0.2.1 192.0.2.1; do
        if who=$(ssh -q "${opts[@]}" "user@$ip" whoami); then
            [[ ${who,,} == *'REDACTED\user'* ]] || continue
            target=user@$ip
            printf 'SSH_TARGET=%s\n' "$target"
            return 0
        fi
    done
    printf '%s\n' 'Known elish Windows host not reachable at .205/.206/.207; no action sent' >&2
    return 1
}
encode() { iconv -f UTF-8 -t UTF-16LE | base64 -w0; }
psrun() { local encoded; encoded=$({ printf '%s\n' '$ProgressPreference = "SilentlyContinue"'; cat; } | encode); ssh "${opts[@]}" "$target" "powershell.exe -NoProfile -EncodedCommand $encoded"; }
find_tablet
case ${1-} in
    health)
        {
            printf '%s\n' 'quser.exe'
            printf '%s\n' 'Get-PnpDevice -PresentOnly -Class Display | Select-Object FriendlyName,Status,Problem | Format-Table -AutoSize'
            printf '%s\n' 'Get-Process -Name FlatOut2 -ErrorAction SilentlyContinue | Select-Object Id,SessionId,Responding,MainWindowTitle | Format-Table -AutoSize'
        } | psrun | tee remote-health.log
        ;;
    state)
        {
            printf '%s\n' 'Get-ScheduledTask -TaskName elish-fo2-warp-20261125 -ErrorAction SilentlyContinue | Select-Object TaskName,State | Format-Table -AutoSize'
            printf '%s\n' 'Get-ScheduledTaskInfo -TaskName elish-fo2-warp-20261125 -ErrorAction SilentlyContinue | Select-Object LastRunTime,LastTaskResult | Format-Table -AutoSize'
            printf '%s\n' 'Get-Process -Name FlatOut2 -ErrorAction SilentlyContinue | Select-Object Id,SessionId,Responding,CPU,MainWindowTitle | Format-Table -AutoSize'
            printf '%s\n' "Get-ChildItem -LiteralPath C:\\Games\\FO2-warp-20261125\\warp -File | Select-Object -First 35 Name,Length,LastWriteTime | Format-Table -AutoSize"
        } | psrun | tee remote-state.log
        ;;
    fetch)
        [[ ${2-} =~ ^(baseline|warp|fl11)$ && ${3-} =~ ^[0-9a-z-]+$ ]]
        mkdir -p "$2"
        scp "${opts[@]}" "$target:$remote/$2/$3*" "$2/"
        ;;
    deploy) scp "${opts[@]}" ui.ps1 ui-dispatch.ps1 game-files.ps1 ../../dgVoodoo.conf "$target:$remote/";;
    deployd3d12)
        scp "${opts[@]}" ui.ps1 ui-dispatch.ps1 game-files.ps1 "$target:$remote/"
        scp "${opts[@]}" ../adreno-flatout2-research/ab-build/d3d12.conf "$target:$remote/d3d12-game.conf"
        ;;
    ui)
        [[ ${2-} =~ ^(baseline|warp|fl11|fl11window|d3d12)$ && ${3-} =~ ^[0-9a-z-]+$ && ${4-} =~ ^(start|key|snap|focus|race|watch|dump|stop)$ && ${5-} =~ ^[A-Za-z,0-9]*$ ]]
        run=$2 step=$3
        mkdir -p "$run"
        printf '& ([scriptblock]::Create((Get-Content -LiteralPath C:\\Games\\FO2-warp-20261125\\ui-dispatch.ps1 -Raw -Encoding UTF8))) -Run "%s" -Step "%s" -Action "%s" -Keys "%s"\n' "$run" "$step" "$4" "${5-}" | psrun
        scp "${opts[@]}" "$target:$remote/$run/$step*" "$run/"
        [[ $(tr -d '\r\n' < "$run/$step.done") == OK ]]
        ;;
    files)
        [[ ${2-} =~ ^(inspect|snapshot|seed|base|resetdevice|warp|fl11|fl11window|d3d12|restored3d12|restore|cleanup)$ ]]
        printf '& ([scriptblock]::Create((Get-Content -LiteralPath C:\\Games\\FO2-warp-20261125\\game-files.ps1 -Raw -Encoding UTF8))) -Mode "%s"\n' "$2" | psrun | tee "files-$2.log"
        ;;
    *) exit 2;;
esac
