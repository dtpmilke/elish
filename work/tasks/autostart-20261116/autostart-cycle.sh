#!/usr/bin/env bash
# autostart-cycle.sh <tag> <preset-rescue.kd|preset-auto.kd|preset-auto-gate.kd|preset-as6.kd|preset-fwt1.kd> — ЧЕРНОВИК 2026-11-16, НЕ ПРОВЕРЕНО НА УСТРОЙСТВЕ.
# Планшет после чистого shutdown /r из Windows садится в Android ИЛИ в fastboot (COMMANDS §3c / nokd-PLAN: Android; §3a: fastboot): обрабатываются оба случая.
# Один цикл debug-cycle.sh с пресетом; БЕЗ arm-once.sh и gpu-arm.ps1. debug-cycle пишет ESP по хеш-гейту (допуск пользователя на каждую загрузку),
# грузит boot-pep12c.sh (гейт e3a1ea06) и шлёт пресет на начальной остановке.
# Маркер work/runs/AUTOSTART-PENDING (создаёт prep.sh arm, снимает ТОЛЬКО подтверждённый cancel):
#   есть маркер -> разрешены только preset-rescue.kd / автостартные (preset-auto.kd, preset-auto-gate.kd, preset-as6.kd); автостартные - только в состоянии state=ARMED (после отправки g состояние = STARTED: дальше только rescue).
#   автостартный пресет без маркера (arm не выполнялся) - отказ. Тег должен быть новым.
# Окружение: AUTOSTART_FB_REBOOT=yes (при fastboot выполнить 'fastboot reboot' - перезагрузка в Android, не прошивка);
#   AUTOSTART_SHUTDOWN=yes|no (чистый shutdown /r /t 0 после ПОДТВЕРЖДЁННОГО cancel; по умолчанию: да для preset-rescue.kd, нет для остальных; для R1 - no: нужна живая система);
#   AUTOSTART_OBSERVE_SEC=N (после cancel держать скрипт и break-watch ещё N с; для полного прогона 1200, запускать скрипт в фоне).
# Всегда сразу после SSH-up: prep.sh <tag> cancel (cancel ПЕРВЫМ, затем снимок). Ветка STOP без CYCLE_READY: если SSH жив - тоже cancel.
set -u
TAG="${1:?tag}"; PN="${2:?имя пресета}"
R=C:/elish-pc; T=$R/work/tasks/autostart-20261116; RUNS="${AUTOSTART_RUNS:-$R/work/runs}"; MARK=$RUNS/AUTOSTART-PENDING   # AUTOSTART_RUNS - только для локальных тестов
export ANDROID_SERIAL=ELISH_SERIAL
export PATH="/c/Users/localuser/AppData/Local/Microsoft/WinGet/Packages/Google.PlatformTools_Microsoft.Winget.Source_8wekyb3d8bbwe/platform-tools:$PATH"
SHUT="${AUTOSTART_SHUTDOWN:-default}"; OBS="${AUTOSTART_OBSERVE_SEC:-0}"
stop() { echo "STOP: $*"; exit 1; }
KEY=/c/elish-pc/secrets/elish_ed25519
# --- (5) маркер ожидания и уникальность тега
case "$PN" in
  preset-rescue.kd) ;;
  preset-auto.kd|preset-auto-gate.kd|preset-as6.kd|preset-fwt1.kd)
    [ -e "$MARK" ] || stop "нет маркера AUTOSTART-PENDING: prep.sh arm не выполнялся - автостарт-цикл без взвода не запускать"
    grep -q '^state=ARMED' "$MARK" || stop "маркер не в состоянии ARMED ($(head -1 "$MARK")): прошлая автостартная загрузка не подтверждена cancel'ом - только preset-rescue.kd" ;;
  *) [ -e "$MARK" ] && stop "есть маркер AUTOSTART-PENDING ($(head -1 "$MARK")): разрешены только preset-rescue.kd / автостартные пресеты" ;;
esac
[ -e "$RUNS/$TAG-cycle.log" ] && stop "тег $TAG уже использовался ($RUNS/$TAG-cycle.log): взять новый"
[ "${AUTOSTART_DRYRUN:-}" = 1 ] && { echo "CHECKS_OK (DRYRUN: устройство не трогалось)"; exit 0; }   # только для локальных тестов
# --- (7) куда сел планшет: Android или fastboot
adb kill-server >/dev/null 2>&1; adb start-server >/dev/null 2>&1
wait_target() { local i; for i in $(seq 1 60); do
    [ "$(adb get-state 2>/dev/null | tr -d '\r')" = device ] && { echo ANDROID; return; }
    fastboot devices 2>/dev/null | tr -d '\r' | grep -a -q '^ELISH_SERIAL' && { echo FASTBOOT; return; }
    sleep 4; done; echo NONE; }
TG=$(wait_target); echo "TARGET=$TG"
case "$TG" in
  ANDROID) ;;
  FASTBOOT)
    [ "${AUTOSTART_FB_REBOOT:-}" = yes ] || stop "планшет в fastboot, debug-cycle требует Android: 'fastboot -s ELISH_SERIAL reboot' (не прошивка) - повторить с AUTOSTART_FB_REBOOT=yes"
    fastboot -s ELISH_SERIAL reboot; echo "fastboot reboot rc=$?"
    for i in $(seq 1 45); do [ "$(adb get-state 2>/dev/null | tr -d '\r')" = device ] && break; sleep 4; done
    [ "$(adb get-state 2>/dev/null | tr -d '\r')" = device ] || stop "после fastboot reboot Android не поднялся за 3 мин" ;;
  *) stop "ни Android, ни fastboot за 4 мин (BSOD на экране при AutoReboot=0 или зависание Windows): кнопка питания, затем PLAN.md п.3.0" ;;
esac
PRESET=$(cygpath -am "$T/$PN")
[ -f "$PRESET" ] || stop "нет пресета $PRESET"
powershell -NoProfile -ExecutionPolicy Bypass -File $R/work/tasks/nokd-20261115/validate-preset.ps1 -Preset "$PRESET" | tail -1 | grep -q 'not_ok=0' || stop "validate-preset"
# --- break-watch: для preset-auto.kd / preset-as6.kd (остановку [HFI-TMO-STOP] не отпускает: это не «Break instruction exception»); убирается по выходу из скрипта
BW=""
cleanup() { if [ -n "$BW" ]; then kill "$BW" 2>/dev/null; sleep 1; rmdir "$RUNS/$TAG-bw.lock" 2>/dev/null; fi; }
trap cleanup EXIT
if [ "$PN" = preset-auto.kd ] || [ "$PN" = preset-as6.kd ] || [ "$PN" = preset-fwt1.kd ]; then bash $T/break-watch.sh $TAG $((OBS + 900)) > $RUNS/$TAG-breakwatch.log 2>&1 & BW=$!; fi
bash $R/tools/boot/debug-cycle.sh "$PRESET" $R/tools/boot/boot-pep12c.sh 2>&1 | tee $RUNS/$TAG-cycle.log
CY_RC=${PIPESTATUS[0]}
echo "BW_PID=${BW:-none}"
# g отправлен => цель живёт без нашего контроля: автостарт-маркер переходит в STARTED (дальше только rescue)
if [ "$PN" != preset-rescue.kd ] && [ -e "$MARK" ] && grep -a -q 'KD_PRESET_TO_GO_SECONDS' $RUNS/$TAG-cycle.log; then sed -i 's/^state=ARMED/state=STARTED/' "$MARK"; fi
# метки kd: хвост out.log с ПОСЛЕДНЕГО подключения (старые прогоны в файле могут быть)
ST=$(grep -a -n 'Kernel Debugger connection established' /c/kd/out.log | tail -1 | cut -d: -f1)
tail -n +${ST:-1} /c/kd/out.log > $RUNS/$TAG-kd.log
grep -a -E '\[(QCDX-ENTRY|QCDX-GATE|QCDX-BLOCK|QCDX-BLOCK-DONE|SA-DDI-RET|ENUM-RET|QCR|QCR-RET|POLL-[A-Z0-9-]+|CP-ERR|SMMU-FLT|VOTE-D|SLEEP-OBS|FST|H-OBS|HFI-TMO-STOP|ANCHOR-[12]|ANCHOR-FAIL|COUNTER-BASE|COUNTER)\]|Breakpoint [0-9]+ hit|bugcheck|BugCheck|KeBugCheck|Possible deadlock' $RUNS/$TAG-kd.log | head -150 > $RUNS/$TAG-markers.txt
echo "CYCLE_RC=$CY_RC markers: $(wc -l < $RUNS/$TAG-markers.txt) строк -> $RUNS/$TAG-markers.txt"
# --- (6) cancel: всегда, если SSH жив
do_shutdown() {
  local ip rc; ip=$(bash $T/prep.sh $TAG alive | sed -n 's/^SSH_UP ip=\([0-9.]*\).*/\1/p')
  [ -n "$ip" ] || { echo "SHUTDOWN: SSH не отвечает"; return 1; }
  timeout 60 ssh -o ConnectTimeout=15 -o HostKeyAlias=192.0.2.1 -i $KEY user@$ip 'shutdown /r /t 0'; rc=$?
  if [ $rc -eq 0 ]; then echo "SHUTDOWN_SENT $(date +%T)"; else echo "SHUTDOWN rc=$rc (ssh мог оборваться при перезагрузке: проверять adb/fastboot)"; fi
  return $rc
}
if ! grep -a -q 'CYCLE_READY_FOR_ARM' $RUNS/$TAG-cycle.log; then
  echo "STOP: цикл не дошёл до CYCLE_READY_FOR_ARM (CYCLE_RC=$CY_RC); решать по PLAN.md п.3.0, не повторять вслепую"
  if bash $T/prep.sh $TAG alive >/dev/null 2>&1; then
    echo "SSH жив - cancel"
    if bash $T/prep.sh $TAG cancel; then [ "$SHUT" = yes ] && do_shutdown; fi
  else
    [ -e "$MARK" ] && echo "SSH не отвечает; Start=3 мог остаться на диске; маркер AUTOSTART-PENDING остаётся: PLAN.md п.3.0 (следующая загрузка - только preset-rescue.kd)"
  fi
  exit 1
fi
bash $T/prep.sh $TAG cancel; CRC=$?
[ "$CRC" -eq 0 ] || echo "STOP: cancel НЕ подтверждён (rc=$CRC): Start=4 не гарантирован, маркер остаётся; следующая загрузка - только preset-rescue.kd"
if [ "$PN" != preset-rescue.kd ]; then   # fw.ps1 - постфактум-свидетельство (до старта qcdx единственный гейт образа - хеш в boot-pep12c.sh)
  IP=$(bash $T/prep.sh $TAG alive | sed -n 's/^SSH_UP ip=\([0-9.]*\).*/\1/p')
  if [ -n "$IP" ]; then
    timeout 120 ssh -o ConnectTimeout=15 -o HostKeyAlias=192.0.2.1 -i $KEY user@$IP 'powershell -NoProfile -ExecutionPolicy Bypass -File C:\Users\user\fw.ps1' > $RUNS/$TAG-fw.log 2>&1
    grep -a -i 'soid\|dm0h' $RUNS/$TAG-fw.log | head -4
  fi
fi
# окно наблюдения: break-watch живёт, пока держится скрипт
if [ "$OBS" -gt 0 ]; then echo "OBSERVE $OBS с (break-watch активен)"; T1=$SECONDS; while [ $((SECONDS - T1)) -lt "$OBS" ]; do sleep 30; done; fi
if [ "$CRC" -eq 0 ]; then
  case "$PN:$SHUT" in
    preset-rescue.kd:no) ;;
    preset-rescue.kd:*|*:yes) do_shutdown ;;
  esac
fi
exit $CRC
