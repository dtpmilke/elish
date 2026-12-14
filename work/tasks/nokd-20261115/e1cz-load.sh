#!/usr/bin/env bash
# e1cz-load.sh [idle_sec] [iterations] [gap_sec] - нагрузка E1cz (как e1cy-load.sh), но остановкой считается ТОЛЬКО маркер [SMMU-FLT-STOP]
# в C:/kd/out.log после старта скрипта: при частых срабатываниях bu13 (до 20000) kd бывает в break мгновенно, и state != running дал бы ложный выход.
# Также завершают скрипт state=target_fatal / no_debuggee. Ничего не меняет на планшете, кроме запуска D3D-теста.
set -u
IDLE="${1:-120}"; N="${2:-12}"; GAP="${3:-25}"; R=C:/elish-pc
OFF=$(stat -c %s /c/kd/out.log)
IP=$(bash $R/tools/boot/wait-ssh.sh | sed -n 's/^SSH_UP ip=\([0-9.]*\).*/\1/p')
[ -n "$IP" ] || echo "$(date +%T) SSH не найден - D3D-тест не запускается, жду только остановку"
K="-o ConnectTimeout=10 -o HostKeyAlias=192.0.2.1 -i /c/elish-pc/secrets/elish_ed25519"
st() { bash $R/tools/kd-v3/kd-cmd.sh status 2>/dev/null | sed -n 2p | grep -o 'state=[a-z_]*'; }
flt() { tail -c +$((OFF+1)) /c/kd/out.log | grep -a -q '\[SMMU-FLT-STOP\]'; }
chk() { if flt; then echo "$(date +%T) KD_STOP [SMMU-FLT-STOP] ($1), kd=$(st)"; exit 0; fi
        case "$(st)" in state=target_fatal|state=no_debuggee) echo "$(date +%T) KD_STATE $(st) ($1)"; exit 0;; esac; }
echo "$(date +%T) LOAD start ip=$IP idle=${IDLE}s n=$N gap=${GAP}s kd=$(st)"
t=0; while [ $t -lt $IDLE ]; do sleep 5; t=$((t+5)); chk "простой t=${t}s"; done
echo "$(date +%T) IDLE done, kd=$(st)"
for i in $(seq 1 $N); do
  if [ -n "$IP" ]; then
    echo "$(date +%T) RUN $i: старт d3d11-draw"
    timeout 40 ssh $K user@$IP 'powershell -NoProfile -ExecutionPolicy Bypass -File C:\elish\gpu\runexe.ps1' 2>&1 | grep -v "post-quantum\|store now\|openssh.com" | tr -d '\r'
  fi
  t=0; while [ $t -lt $GAP ]; do sleep 5; t=$((t+5)); chk "run $i, +${t}s"; done
done
echo "$(date +%T) LOAD done без остановки, kd=$(st)"
