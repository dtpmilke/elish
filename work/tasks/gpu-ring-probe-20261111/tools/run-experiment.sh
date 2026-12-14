#!/usr/bin/env bash
# run-experiment.sh <helper.py> <helper-args...>
# Один воспроизводимый прогон: вернуть планшет в Android -> debug-cycle -> (stray break -> Continue) -> гейты ->
# helper + ОДИН gpu-arm -> ждать итог -> при раннем сбое StartDevice (c0000001 без [PATCH]) один авто-повтор.
# Сам НЕ пишет ESP вручную (это делает tools/boot/debug-cycle.sh с гейтами). Устройство: serial ELISH_SERIAL.
set -u
R=/c/elish-pc
SP=/c/elish-pc/work/tasks/gpu-ring-probe-20261111/tools   # helper'ы и lsproc.ps1 лежат здесь
HELPER="$1"; shift
HARGS="$*"
export ANDROID_SERIAL=ELISH_SERIAL
SSHK="-o HostKeyAlias=192.0.2.1 -o ConnectTimeout=6 -o BatchMode=yes -i $R/secrets/elish_ed25519"
SSH="ssh $SSHK user@192.0.2.1"
KDSEND="powershell -NoProfile -ExecutionPolicy Bypass -File $R/tools/kd-v3/kd-send.ps1 -Force -KdDir C:/kd -TimeoutSeconds 30"
LOG=$R/work/runs/run-experiment-$(date +%H%M%S).log
say() { echo "[$(date +%H:%M:%S)] $*" | tee -a "$LOG"; }
kdstate() { bash $R/tools/kd-v3/kd-cmd.sh status 2>&1 | sed -n 2p | sed 's/.*state=\([a-z_]*\).*/\1/'; }
kill_helpers() {
  powershell -NoProfile -ExecutionPolicy Bypass -File "$(cygpath -m $SP/lsproc.ps1)" | grep -i kickloop | cut -d$'\t' -f1 | while read p; do taskkill //F //PID $p >/dev/null 2>&1; done
}
android_up() { adb -s ELISH_SERIAL get-state 2>/dev/null | grep -q device && [ "$(adb -s ELISH_SERIAL shell getprop sys.boot_completed 2>/dev/null | tr -d '\r')" = 1 ]; }

ensure_android() {
  android_up && { say "Android уже поднят"; return 0; }
  for round in 1 2 3; do
    ST=$(kdstate); say "возврат в Android, kd state=$ST (попытка $round)"
    # дать цели определиться: running может мгновенно стать break (kick) - ждём до 40 с
    for i in $(seq 1 13); do [ "$ST" = running ] || break; sleep 3; ST=$(kdstate); done
    if [ "$ST" = break ] || [ "$ST" = target_fatal ]; then
      $KDSEND -Command '.reboot' -AllowDanger </dev/null 2>&1 | grep -a -E '"State"' | head -1
    elif timeout 8 $SSH whoami 2>/dev/null | tr -d '\r' | grep -q .; then
      timeout 20 $SSH 'shutdown /r /t 0' >/dev/null 2>&1
    fi
    for i in $(seq 1 36); do android_up && { say "Android поднят"; return 0; }; sleep 5; done
  done
  say "НЕ УДАЛОСЬ вернуть Android"; return 1
}

wait_ssh() {  # проходит stray break'и (Continue) до SSH, максимум ~9 минут
  for i in $(seq 1 90); do
    if [ "$(kdstate)" = break ] && tail -c 700 /c/kd/out.log | grep -a -q "Break instruction"; then
      $KDSEND -Continue </dev/null >/dev/null 2>&1
    fi
    timeout 8 $SSH whoami 2>/dev/null | tr -d '\r' | grep -q . && return 0
    sleep 6
  done; return 1
}

one_run() {
  kill_helpers
  ensure_android || return 2
  say "debug-cycle"
  bash $R/tools/boot/debug-cycle.sh C:/elish-pc/work/tasks/gpu-ring-probe-20261111/preset/preset-e1bf.kd C:/elish-pc/tools/boot/boot-pep12c.sh > $R/work/runs/rx-cycle.log 2>&1
  tail -1 $R/work/runs/rx-cycle.log | grep -q CYCLE_READY_FOR_ARM || { grep -q "SSH не поднялся" $R/work/runs/rx-cycle.log && { say "SSH ещё нет, продолжаю stray break'и"; wait_ssh || { say "SSH не поднялся"; return 3; }; } || { say "цикл остановился: $(tail -1 $R/work/runs/rx-cycle.log)"; return 3; }; }
  OFF=$(cat /tmp/off.txt)
  say "гейты"; $SSH 'powershell -NoProfile -ExecutionPolicy Bypass -File C:\Users\user\fw.ps1' 2>&1 | grep -E "SOID|STNX" | tee -a "$LOG"
  say "helper + arm"
  (python "$(cygpath -m $SP/$HELPER)" 700 3f 1.0 $HARGS > $R/work/runs/rx-helper.out 2>&1 &)
  sleep 3
  (timeout 170 $SSH 'powershell -NoProfile -ExecutionPolicy Bypass -File C:\elish\gpu\gpu-arm.ps1' > $R/work/runs/rx-arm.log 2>&1 &)
  # ждём SNAPSHOT / final state / ранний отказ StartDevice (до 9 минут)
  for i in $(seq 1 110); do
    tail -c +$((OFF+1)) /c/kd/out.log 2>/dev/null | tr -d '\r' > $R/work/runs/rx-arm-kd.log
    HLOG=$(ls -t $R/work/tasks/gpu-ring-probe-20261111/E1b*-kickloop.log 2>/dev/null | head -1)
    [ -n "$HLOG" ] && grep -q -E "SNAPSHOT|final state|Traceback" "$HLOG" && { say "результат: $HLOG"; return 0; }
    if grep -a -A1 "^\[SA-DDI-RET\]" $R/work/runs/rx-arm-kd.log | grep -a -q "w0=c0000001" && ! grep -a -q "^\[PATCH\]" $R/work/runs/rx-arm-kd.log; then
      say "ранний отказ StartDevice (c0000001, нет [PATCH]) - нерепрезентативно"; return 4; fi
    sleep 5
  done
  say "таймаут ожидания результата"; return 5
}

for attempt in 1 2; do
  one_run; rc=$?
  say "one_run rc=$rc"
  [ $rc -eq 4 ] && { say "авто-повтор"; continue; }
  break
done
kill_helpers
HLOG=$(ls -t $R/work/tasks/gpu-ring-probe-20261111/E1b*-kickloop.log 2>/dev/null | head -1)
say "лог helper: $HLOG"; [ -n "$HLOG" ] && tail -40 "$HLOG" | cut -c1-200 | tee -a "$LOG"
say "цель оставлена на kick/в fatal - вернуть в Android следующим запуском (ensure_android)"
exit $rc
