#!/usr/bin/env bash
# e1de-shots.sh <n> <period_s> <phase> — n снимков открытого «Пуска» (startshot2.ps1 через itask.ps1) с периодом period_s.
# Кадр -> work/runs/e1de-shots/<phase>-<HHMMSS>.png (время ПК), лог планшета -> work/runs/e1dc-shots/startshot2.log.
# На планшете только нажатия Esc/Win и PNG в C:\elish\gpu. Выход раньше: [SMMU-FLT-STOP] в out.log после старта или kd target_fatal/no_debuggee.
# Пример: bash work/tasks/nokd-20261115/e1de-shots.sh 1 0 t0 ; ... 5 120 A ; ... 10 120 B
set -u
N="${1:?n}"; P="${2:?period}"; PH="${3:?phase}"; R=C:/elish-pc; D=$R/work/runs/e1de-shots
mkdir -p "$D"
OFF=$(stat -c %s /c/kd/out.log)
IP=$(bash $R/tools/boot/wait-ssh.sh | sed -n 's/^SSH_UP ip=\([0-9.]*\).*/\1/p')
[ -n "$IP" ] || { echo "STOP: SSH не найден"; exit 1; }
K="-o ConnectTimeout=10 -o HostKeyAlias=192.0.2.1 -i /c/elish-pc/secrets/elish_ed25519"
st() { bash $R/tools/kd-v3/kd-cmd.sh status 2>/dev/null | sed -n 2p | grep -o 'state=[a-z_]*'; }
for i in $(seq 1 "$N"); do
  t0=$(date +%s)
  if tail -c +$((OFF+1)) /c/kd/out.log | grep -a -q '\[SMMU-FLT-STOP\]'; then echo "$(date +%T) KD_STOP [SMMU-FLT-STOP]"; exit 0; fi
  case "$(st)" in state=target_fatal|state=no_debuggee) echo "$(date +%T) KD_STATE $(st)"; exit 0;; esac
  timeout 40 ssh $K user@$IP 'powershell -NoProfile -ExecutionPolicy Bypass -File C:\elish\gpu\itask.ps1 -Script startshot2.ps1' 2>&1 | grep -a -v "post-quantum\|store now\|openssh.com" | tr -d '\r'
  sleep 15
  F="$D/$PH-$(date +%H%M%S).png"
  if timeout 60 scp $K user@$IP:/elish/gpu/start-last.png "$F" >/dev/null 2>&1; then echo "$(date +%T) $PH $i/$N -> $(basename "$F")"; else echo "$(date +%T) $PH $i/$N scp FAIL"; fi
  timeout 30 scp $K user@$IP:/elish/gpu/startshot2.log "$D/startshot2.log" >/dev/null 2>&1
  tail -n 1 "$D/startshot2.log" 2>/dev/null | tr -d '\r'
  [ "$i" -lt "$N" ] || break
  left=$(( P - ($(date +%s) - t0) )); [ $left -gt 0 ] && sleep $left
done
echo "$(date +%T) SHOTS $PH done"
