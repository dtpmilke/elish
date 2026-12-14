#!/usr/bin/env bash
# e1cy-load.sh [idle_sec] [iterations] [gap_sec] — скриптовая нагрузка для прогона-наблюдения (после arm-once.sh):
# сначала только рабочий стол/DWM (idle_sec), затем D3D-тест Codex (C:\elish\gpu\runexe.ps1 — второй GPU-процесс, 8 кадров)
# раз в gap_sec, пока kd не остановится (state != running) или не кончатся итерации. Ничего не меняет на планшете, кроме запуска теста.
# Вывод с отметками времени ПК; запускать в фоне, лог перенаправлять в work/runs/<tag>-load.log.
set -u
IDLE="${1:-120}"; N="${2:-12}"; GAP="${3:-25}"; R=C:/elish-pc
IP=$(bash $R/tools/boot/wait-ssh.sh | sed -n 's/^SSH_UP ip=\([0-9.]*\).*/\1/p')
[ -n "$IP" ] || { echo "STOP: SSH не найден"; exit 1; }
K="-o ConnectTimeout=10 -o HostKeyAlias=192.0.2.1 -i /c/elish-pc/secrets/elish_ed25519"
st() { bash $R/tools/kd-v3/kd-cmd.sh status 2>/dev/null | sed -n 2p | grep -o 'state=[a-z_]*'; }
echo "$(date +%T) LOAD start ip=$IP idle=${IDLE}s n=$N gap=${GAP}s kd=$(st)"
t=0
while [ $t -lt $IDLE ]; do
  sleep 5; t=$((t+5)); s=$(st)
  [ "$s" = "state=running" ] || { echo "$(date +%T) KD_STOP $s во время простоя (t=${t}s)"; exit 0; }
done
echo "$(date +%T) IDLE done, kd=$(st)"
for i in $(seq 1 $N); do
  echo "$(date +%T) RUN $i: старт d3d11-draw"
  timeout 40 ssh $K user@$IP 'powershell -NoProfile -ExecutionPolicy Bypass -File C:\elish\gpu\runexe.ps1' 2>&1 | grep -v "post-quantum\|store now\|openssh.com" | tr -d '\r'
  t=0
  while [ $t -lt $GAP ]; do
    sleep 5; t=$((t+5)); s=$(st)
    [ "$s" = "state=running" ] || { echo "$(date +%T) KD_STOP $s (run $i, +${t}s)"; exit 0; }
  done
  timeout 30 ssh $K user@$IP 'powershell -NoProfile -Command "Get-Content C:\elish\gpu\d3d11-draw.log -Tail 2"' 2>&1 | grep -v "post-quantum\|store now\|openssh.com" | tr -d '\r' | sed "s/^/$(date +%T) LOG $i: /"
done
echo "$(date +%T) LOAD done без остановки kd, kd=$(st)"
