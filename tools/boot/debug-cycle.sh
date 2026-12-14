#!/usr/bin/env bash
# debug-cycle.sh <preset.kd> [uefi-boot-script] - один цикл отладочной загрузки с гейтами; СТОП на первом отказе.
# Предусловие: планшет в Android (adb device), kd-обёртка не нужна живой (скрипт сам перезапускает).
# ESP пишет скрипт по допуску пользователя (esp-write.sh с хеш-гейтом). Только первый gpu-arm показателен (делается отдельно).
set -u
P="$1"; B="${2:-C:/elish-pc/tools/boot/boot-resi14.sh}"
R=C:/elish-pc; F() { echo "STOP: $1"; exit 1; }
[ -f "$P" ] || F "нет пресета $P"
adb get-state 2>/dev/null | grep -q device || F "планшет не в Android"
for i in $(seq 1 30); do [ "$(adb shell getprop sys.boot_completed 2>/dev/null | tr -d '\r')" = 1 ] && break; sleep 4; done
[ "$(adb shell getprop sys.boot_completed 2>/dev/null | tr -d '\r')" = 1 ] || F "Android не загрузился"
echo x > /c/kd/stop; for i in $(seq 1 15); do bash $R/tools/kd-v3/kd-cmd.sh status 2>&1 | sed -n 2p | grep -q "wrapper alive" || break; sleep 2; done
powershell -NoProfile -ExecutionPolicy Bypass -File $R/tools/kd-v3/kd-start.ps1 | grep -q '^OK' || F "kd-start"
timeout 120 bash $R/tools/boot/esp-stage.sh > /tmp/stage.txt 2>&1
LV=$(grep '^LIVE=' /tmp/stage.txt | cut -d= -f2); FX=$(grep '^FIX=' /tmp/stage.txt | cut -d= -f2)
[ -n "$LV" ] && [ -n "$FX" ] || { tail -3 /tmp/stage.txt; F "esp-stage не дал LIVE/FIX"; }
[ "$(stat -c %s $R/work/runs/esp/$LV)" = 1073741824 ] || F "снимок ESP неполный"
H=$(sha256sum $R/work/runs/esp/$LV | cut -c1-64)
bash $R/tools/boot/esp-write.sh $R/work/runs/esp/$FX $H 2>&1 | tail -1 | grep -q ESP_WRITE_VERIFIED || F "запись ESP"
timeout 60 bash "$B" 2>&1 | tail -1 | grep -q BOOT_SENT || F "fastboot boot"
for i in $(seq 1 40); do tail -c 600 /c/kd/out.log | grep -a -q 'nt!DebugService2' && break; sleep 3; done
tail -c 600 /c/kd/out.log | grep -a -q 'nt!DebugService2' || F "нет начальной остановки kd"
S() { powershell -NoProfile -ExecutionPolicy Bypass -File $R/tools/kd-v3/kd-send.ps1 "$@" -Force -KdDir C:/kd -TimeoutSeconds 30 </dev/null; }
PRESET_START=$SECONDS
S -Command '.echo probe' >/dev/null 2>&1 || F "нет ACK на начальной остановке KD"
S -CommandFile "$(cygpath -am "$P")" > /tmp/o.txt 2>&1 || {
  tail -24 /tmp/o.txt
  F "пресет отклонён, цель оставлена на остановке KD"
}
stat -c %s /c/kd/out.log > /tmp/off.txt
S -Continue > /tmp/o.txt 2>&1
[ "$?" -eq 3 ] || { tail -24 /tmp/o.txt; F "KD не подтвердил отправку g"; }
echo "KD_PRESET_TO_GO_SECONDS=$((SECONDS - PRESET_START))"
timeout 420 bash $R/tools/boot/wait-ssh.sh || F "SSH не поднялся"
echo CYCLE_READY_FOR_ARM
