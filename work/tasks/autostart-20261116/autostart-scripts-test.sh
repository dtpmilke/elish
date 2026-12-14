#!/usr/bin/env bash
# autostart-scripts-test.sh — локальная проверка логики prep.sh и autostart-cycle.sh на ПОДДЕЛЬНЫХ ssh/scp (устройство, kd и work/runs не трогаются).
# ЧЕРНОВИК 2026-11-16. Запуск: bash work/tasks/autostart-20261116/autostart-scripts-test.sh. Ожидание: 'RESULT: все N проверок PASS'.
set -u
T=C:/elish-pc/work/tasks/autostart-20261116
W=$(mktemp -d); mkdir -p "$W/bin" "$W/runs" "$W/stub"
cat > "$W/bin/ssh" <<'EOS'
#!/usr/bin/env bash
cmd="$*"; D="${STUB_DIR:?}"
case "$cmd" in
  *whoami*) if [ "${STUB_DEAD_AFTER_ARM:-0}" = 1 ] && [ -e "$D/arm_done" ]; then exit 255; fi; echo user; exit 0 ;;
  *autostart-snapshot.ps1*) echo "Start=4"; echo "StartOverride: absent"; exit 0 ;;
  *"autostart-prep.ps1 -Cancel"*)
    case "${STUB_CANCEL:-ok}" in
      ok) echo "t CANCEL: Start=4"; echo "t FLUSH: ok"; echo "t STARTOVERRIDE: absent"; exit 0 ;;
      so) echo "t CANCEL: Start=4"; echo "t FLUSH: ok"; echo "t STARTOVERRIDE: PRESENT values=0=3"; exit 3 ;;
      noflush) echo "t CANCEL: Start=4"; echo "t FLUSH: warn"; echo "t STARTOVERRIDE: absent"; exit 4 ;;
      fail) echo "powershell: ошибка"; exit 1 ;;
    esac ;;
  *"autostart-prep.ps1 -Arm -Reboot"*)
    touch "$D/arm_done"
    case "${STUB_ARM:-ok}" in
      ok) echo READY; echo "t REBOOT_SCHEDULED (shutdown /r /t 3)"; exit 0 ;;
      dropped) echo READY; echo "t REBOOT_SCHEDULED (shutdown /r /t 3)"; exit 255 ;;
      failed) echo "t ARM ERROR: boom - откат на Start=4"; echo "t ROLLBACK: Start=4"; exit 1 ;;
    esac ;;
  *"gpu-arm.ps1 -Disarm"*) echo "QCDX Start=4"; exit 0 ;;
  *"reg query"*) echo "Start REG_DWORD 0x4"; exit 0 ;;
esac
echo "stub ssh: неожиданная команда: $cmd" >&2; exit 99
EOS
cat > "$W/bin/scp" <<'EOS'
#!/usr/bin/env bash
[ "${STUB_SCP_FAIL:-0}" = 1 ] && exit 1
exit 0
EOS
chmod +x "$W/bin/ssh" "$W/bin/scp"
export PATH="$W/bin:$PATH" STUB_DIR="$W/stub" AUTOSTART_RUNS="$W/runs" PREP_UNCERTAIN_WAIT=1
P=0; F=0; N=0
ok()   { echo "PASS $*"; P=$((P+1)); }
bad()  { echo "FAIL $*"; F=$((F+1)); }
# t <имя> <ожид.rc> <шаблон-в-выводе|-> <ожид.маркер present|absent> <запрещённый шаблон|-> -- <команда...>
t() { local name="$1" rc_exp="$2" pat="$3" mk="$4" npat="$5"; shift 6
  local out rc; out=$("$@" 2>&1); rc=$?; N=$((N+1))
  local e=""
  [ "$rc" = "$rc_exp" ] || e="$e rc=$rc(ожид. $rc_exp)"
  [ "$pat" = - ] || echo "$out" | grep -a -q "$pat" || e="$e нет '$pat'"
  [ "$npat" = - ] || { echo "$out" | grep -a -q "$npat" && e="$e есть запрещённое '$npat'"; }
  if [ "$mk" = present ]; then [ -e "$W/runs/AUTOSTART-PENDING" ] || e="$e маркера нет"; else [ ! -e "$W/runs/AUTOSTART-PENDING" ] || e="$e маркер остался"; fi
  [ -z "$e" ] && ok "$name" || bad "$name:$e"; }
mark() { echo "state=$1 tag=x time=t ip=1" > "$W/runs/AUTOSTART-PENDING"; }
unmark() { rm -f "$W/runs/AUTOSTART-PENDING"; }
reset() { rm -f "$W/stub/arm_done"; unset STUB_CANCEL STUB_ARM STUB_SCP_FAIL STUB_DEAD_AFTER_ARM AUTOSTART_CONFIRM; }
# ---- cancel
reset; mark ARMED;  t "cancel подтверждён: маркер снят"            0 CANCEL_CONFIRMED absent -                 -- bash $T/prep.sh c1 cancel
reset; mark ARMED;  export STUB_CANCEL=so;      t "cancel + подключ StartOverride: НЕ подтверждён, маркер остаётся" 1 'CANCEL_NOT_CONFIRMED rc=3' present CANCEL_CONFIRMED -- bash $T/prep.sh c2 cancel
reset; mark ARMED;  export STUB_CANCEL=noflush; t "cancel без подтверждённого flush: маркер остаётся"           1 'CANCEL_NOT_CONFIRMED rc=4' present CANCEL_CONFIRMED -- bash $T/prep.sh c3 cancel
reset; mark ARMED;  export STUB_SCP_FAIL=1;     t "ошибка scp не мешает cancel (используется ps1 на планшете)"   0 'WARN: scp' absent -                -- bash $T/prep.sh c4 cancel
reset; mark ARMED;  export STUB_CANCEL=fail;    t "ps1-cancel упал: запасной gpu-arm -Disarm, маркер остаётся"    1 FALLBACK present CANCEL_CONFIRMED  -- bash $T/prep.sh c5 cancel
# ---- arm
reset; unmark; export AUTOSTART_CONFIRM=yes;                       t "arm ok: REBOOT_SENT, маркер ARMED" 0 REBOOT_SENT present -     -- bash $T/prep.sh a1 arm
grep -q '^state=ARMED' "$W/runs/AUTOSTART-PENDING" && ok "маркер state=ARMED" || bad "маркер не ARMED"; N=$((N+1))
reset; unmark; export AUTOSTART_CONFIRM=yes STUB_ARM=failed;       t "arm failed (нет READY): автоотмена, маркер снят, REBOOT_SENT нет" 1 CANCEL_CONFIRMED absent REBOOT_SENT -- bash $T/prep.sh a2 arm
reset; unmark; export AUTOSTART_CONFIRM=yes STUB_SCP_FAIL=1;       t "arm: scp упал - ничего не взведено, маркера нет" 1 'STOP: scp' absent REBOOT_SENT -- bash $T/prep.sh a3 arm
reset; unmark;                                                     t "arm без AUTOSTART_CONFIRM - отказ" 1 'STOP: нужен AUTOSTART_CONFIRM' absent - -- bash $T/prep.sh a4 arm
reset; mark STARTED; export AUTOSTART_CONFIRM=yes;                 t "arm при существующем маркере - отказ" 1 'STOP: маркер' present REBOOT_SENT -- bash $T/prep.sh a5 arm
reset; unmark; export AUTOSTART_CONFIRM=yes STUB_ARM=dropped;      t "arm: обрыв ssh (rc 255) и Windows жива => cancel, REBOOT_SENT нет" 1 CANCEL_CONFIRMED absent REBOOT_SENT -- bash $T/prep.sh a6 arm
reset; unmark; export AUTOSTART_CONFIRM=yes STUB_ARM=dropped STUB_DEAD_AFTER_ARM=1; t "arm: обрыв ssh и связь пропала => rc 2, маркер остаётся, REBOOT_SENT нет" 2 ARM_UNCERTAIN present REBOOT_SENT -- bash $T/prep.sh a7 arm
# ---- autostart-cycle: отказы по маркеру/тегу (AUTOSTART_DRYRUN=1 - до обращения к adb)
export AUTOSTART_DRYRUN=1; reset
unmark; mark ARMED; t "cycle: маркер + чужой пресет - отказ"          1 'разрешены только' present - -- bash $T/autostart-cycle.sh k1 preset-foo.kd
unmark; mark STARTED; t "cycle: STARTED + preset-auto.kd - отказ"      1 'только preset-rescue.kd' present - -- bash $T/autostart-cycle.sh k2 preset-auto.kd
unmark; t "cycle: preset-auto.kd без маркера - отказ"                  1 'нет маркера' absent - -- bash $T/autostart-cycle.sh k3 preset-auto.kd
mark ARMED; t "cycle: ARMED + preset-auto.kd - допускается"            0 CHECKS_OK present - -- bash $T/autostart-cycle.sh k4 preset-auto.kd
mark ARMED; t "cycle: ARMED + preset-auto-gate.kd - допускается"       0 CHECKS_OK present - -- bash $T/autostart-cycle.sh k5 preset-auto-gate.kd
mark STARTED; t "cycle: STARTED + preset-rescue.kd - допускается"      0 CHECKS_OK present - -- bash $T/autostart-cycle.sh k6 preset-rescue.kd
unmark; touch "$W/runs/k7-cycle.log"; t "cycle: тег уже использовался - отказ" 1 'уже использовался' absent - -- bash $T/autostart-cycle.sh k7 preset-rescue.kd
unmark; t "cycle: без маркера rescue/другой пресет - не отказ по маркеру" 0 CHECKS_OK absent - -- bash $T/autostart-cycle.sh k8 preset-rescue.kd
rm -rf "$W"
[ "$F" -eq 0 ] && echo "RESULT: все $P проверок PASS" || echo "RESULT: $F FAIL из $((P+F))"
