#!/usr/bin/env bash
set -euo pipefail
export MSYS_NO_PATHCONV=1
export MSYS2_ARG_CONV_EXCL='*'
root=C:/elish-pc
key="$root/secrets/elish_ed25519"
peer=user@192.0.2.1
scp -o HostKeyAlias=192.0.2.1 -o BatchMode=yes -o ConnectTimeout=8 -i "$key" "$root/work/dev/signed/qcdxkm8250-s4a-p1x.sys" "$peer:/elish/pkg/fwt3e-p1x.sys"
scp -o HostKeyAlias=192.0.2.1 -o BatchMode=yes -o ConnectTimeout=8 -i "$key" "$root/work/tasks/gmu-fwt1-20261117/fwt3-control/switch-control.ps1" "$peer:/elish/pkg/fwt3e-switch.ps1"
powershell -NoProfile -ExecutionPolicy Bypass -File "$root/tools/remote-ps.ps1" -ScriptPath "$root/work/tasks/gmu-fwt1-20261117/rollback-fwt3e.ps1" -Address 192.0.2.1
