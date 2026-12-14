#!/usr/bin/env bash
set -euo pipefail
export MSYS_NO_PATHCONV=1
export MSYS2_ARG_CONV_EXCL='*'
action=${1:?stage or state or arm or cancel or end}
root=C:/elish-pc
remote=C:/elish/pkg/early1-control
peer=user@192.0.2.1
opts=(-o HostKeyAlias=192.0.2.1 -o ConnectTimeout=8 -o BatchMode=yes -o ServerAliveInterval=8 -o ServerAliveCountMax=2 -i "$root/secrets/elish_ed25519")
if [ "$action" = stage ]; then
  scp "${opts[@]}" -r "$root/work/tasks/gmu-fwt1-20261117/early1-control" "$peer:/elish/pkg/"
  action=state
fi
case "$action" in
  state) script=state.ps1; extra= ;;
  arm) script=arm-control.ps1; extra= ;;
  cancel) script=autostart-prep.ps1; extra=-Cancel ;;
  end) script=end.ps1; extra= ;;
  *) exit 2 ;;
esac
ssh "${opts[@]}" "$peer" "powershell -NoProfile -ExecutionPolicy Bypass -File $remote/$script $extra"
