#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
exec > >(tee install-game.log) 2>&1
target=user@192.0.2.1
opts=(-o HostKeyAlias=192.0.2.1 -o StrictHostKeyChecking=yes -o BatchMode=yes -o ConnectTimeout=6 -i /c/elish-pc/secrets/elish_ed25519)
encoded=$(iconv -f UTF-8 -t UTF-16LE install-tablet.ps1 | base64 -w0)
ssh "${opts[@]}" "$target" 'if exist "C:\Games\FlatOut 2" exit /b 3 & if exist C:\Games\FO2-warp-20261125 exit /b 4 & mkdir C:\Games\FO2-warp-20261125'
printf '%s\n' 'Uploading original GOG setup and data (2.92 GB)'
scp "${opts[@]}" '/c/Users/localuser/Downloads/FlatOut 2/setup_flatout_2_1.0_(26697).exe' '/c/Users/localuser/Downloads/FlatOut 2/setup_flatout_2_1.0_(26697)-1.bin' "$target:C:/Games/FO2-warp-20261125/"
printf '%s\n' 'Starting GOG setup'
rc=0
ssh "${opts[@]}" "$target" "powershell.exe -NoProfile -EncodedCommand $encoded" || rc=$?
scp "${opts[@]}" "$target:C:/Games/FO2-warp-20261125/install-inno.log" ./install-inno.log || :
exit "$rc"
