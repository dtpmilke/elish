#!/usr/bin/env bash
set -euo pipefail
export MSYS_NO_PATHCONV=1
export MSYS2_ARG_CONV_EXCL='*'
action=${1:?stage or arm or cancel or end or rollback}
root=C:/elish-pc
dir="$root/work/tasks/gmu-fwt1-20261117/retention-candidate"
remote=C:/elish/pkg/retention-candidate
peer=user@192.0.2.1
opts=(-o HostKeyAlias=192.0.2.1 -o ConnectTimeout=8 -o BatchMode=yes -o ServerAliveInterval=8 -o ServerAliveCountMax=2 -i "$root/secrets/elish_ed25519")
if [ "$action" = stage ]; then
  scp "${opts[@]}" -r "$dir" "$peer:/elish/pkg/"
  scp "${opts[@]}" "$root/work/dev/signed/qcdxkm8250-s4a-p1x.sys" "$peer:/elish/pkg/retention-candidate/p1x.sys"
  action=apply
fi
case "$action" in
  apply|rollback|end) script="$action.ps1"; extra= ;;
  arm) script=arm-control.ps1; extra= ;;
  cancel) script=autostart-prep.ps1; extra=-Cancel ;;
  *) exit 2 ;;
esac
ssh "${opts[@]}" "$peer" "powershell -NoProfile -ExecutionPolicy Bypass -File $remote/$script $extra"
