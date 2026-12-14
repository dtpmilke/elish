#!/usr/bin/env bash
# od1-reg.sh read|apply|rollback - прогон OD1 (work/tasks/onedisplay-20261116/RUN-OD1.md). Запускать после CYCLE_READY_FOR_ARM и ДО arm-once.sh
# (qcdx снимает реестр один раз при старте). Обёртка над work/tasks/nokd-20261115/dxkmd-reg.sh с воротами по совету Codex (CODEX-REVIEW.md):
#   read     - только чтение. Ворота: REG_RC=0, QCDX Start = 4, в DriverStore ровно p1v, значения DisableExternal ещё нет. Пишет work/runs/od1-pre.txt.
#   apply    - нужен OD1_GO=1 и PRE_ABSENT. Пишет HKLM\SOFTWARE\QCOM\Drivers\DxKMD\DISPLAY\DisableExternal = 4 (DWORD). Успех только после обратного чтения 0x4.
#   verify   - только чтение (OD2 и далее): ворота как у read, но значение ДОЛЖНО быть и равняться REG_DWORD 0x4. Пишет PRE_PRESENT_4.
#   rollback - нужен OD1_GO=1. Удаляет только это значение (пустой ключ DISPLAY удаляется); успех = значения нет в обратном чтении.
set -u
M="${1:?read|verify|apply|rollback}"; R=C:/elish-pc; RUNS=$R/work/runs
REG="bash $R/work/tasks/nokd-20261115/dxkmd-reg.sh"
EXP=3E7E81009ACAC3734811AD84C747D5EFA4E4060E
PRE=$RUNS/od1-pre.txt
clean() { grep -a -v "post-quantum\|store now\|openssh.com" "$1" | tr -d '\r'; }
stop() { echo "STOP: $1"; exit 1; }
case "$M" in
  read)
    rm -f "$PRE"
    $REG od1 DISPLAY DisableExternal > $RUNS/od1-reg-read.out 2>&1
    L=$RUNS/od1-reg-DisableExternal.txt
    [ -f "$L" ] || { cat $RUNS/od1-reg-read.out; stop "нет лога чтения"; }
    clean "$L"
    grep -q "REG_RC=0" $RUNS/od1-reg-read.out || stop "ssh/powershell вернул не 0"
    clean "$L" | grep -q "QCDX Start = 4" || stop "QCDX Start не 4"
    n=$(clean "$L" | grep -c -i "^sys ")
    m=$(clean "$L" | grep -c -i "^sys $EXP ")
    [ "$n" -ge 1 ] && [ "$n" = "$m" ] || stop "в DriverStore не p1v (строк sys=$n, из них p1v=$m)"
    if clean "$L" | grep -q -i "DisableExternal"; then echo PRE_PRESENT > "$PRE"; stop "DisableExternal уже есть: откат удалением не вернёт исходное состояние"; fi
    echo PRE_ABSENT > "$PRE"
    echo "READ OK: p1v, Start=4, DisableExternal отсутствует" ;;
  verify)
    rm -f "$PRE"
    $REG od1 DISPLAY DisableExternal > $RUNS/od1-reg-verify.out 2>&1
    L=$RUNS/od1-reg-DisableExternal.txt
    [ -f "$L" ] || { cat $RUNS/od1-reg-verify.out; stop "нет лога чтения"; }
    clean "$L"
    grep -q "REG_RC=0" $RUNS/od1-reg-verify.out || stop "ssh/powershell вернул не 0"
    clean "$L" | grep -q "QCDX Start = 4" || stop "QCDX Start не 4"
    n=$(clean "$L" | grep -c -i "^sys ")
    m=$(clean "$L" | grep -c -i "^sys $EXP ")
    [ "$n" -ge 1 ] && [ "$n" = "$m" ] || stop "в DriverStore не p1v (строк sys=$n, из них p1v=$m)"
    clean "$L" | grep -E -q "DisableExternal +REG_DWORD +0x4$" || stop "DisableExternal не равен REG_DWORD 0x4"
    echo PRE_PRESENT_4 > "$PRE"
    echo "VERIFY OK: p1v, Start=4, DisableExternal REG_DWORD 0x4" ;;
  apply)
    [ "${OD1_GO:-0}" = 1 ] || { echo "DRY: записал бы DISPLAY/DisableExternal=4 (нужен OD1_GO=1)"; exit 2; }
    grep -q PRE_ABSENT "$PRE" 2>/dev/null || stop "сначала read (нужен PRE_ABSENT)"
    $REG od1 DISPLAY DisableExternal 4 > $RUNS/od1-reg-apply.out 2>&1
    L=$RUNS/od1-reg-DisableExternal-set4.txt
    [ -f "$L" ] || { cat $RUNS/od1-reg-apply.out; stop "нет лога записи"; }
    clean "$L"
    grep -q "REG_RC=0" $RUNS/od1-reg-apply.out || stop "ssh/powershell вернул не 0"
    clean "$L" | sed -n '/--- DxKMD after:/,$p' | grep -E -q "DisableExternal +REG_DWORD +0x4$" || stop "обратное чтение не показало DisableExternal REG_DWORD 0x4"
    echo "APPLY OK: обратное чтение DisableExternal REG_DWORD 0x4" ;;
  rollback)
    [ "${OD1_GO:-0}" = 1 ] || { echo "DRY: удалил бы DISPLAY/DisableExternal (нужен OD1_GO=1)"; exit 2; }
    $REG od1 DISPLAY DisableExternal -Remove > $RUNS/od1-reg-rollback.out 2>&1
    L=$RUNS/od1-reg-DisableExternal-remove.txt
    [ -f "$L" ] || { cat $RUNS/od1-reg-rollback.out; stop "нет лога удаления"; }
    clean "$L"
    grep -q "REG_RC=0" $RUNS/od1-reg-rollback.out || stop "ssh/powershell вернул не 0"
    clean "$L" | grep -q -- "--- DxKMD after:" || stop "нет обратного чтения"
    if clean "$L" | sed -n '/--- DxKMD after:/,$p' | grep -q -i "DisableExternal"; then stop "значение всё ещё есть"; fi
    echo "ROLLBACK OK: DisableExternal отсутствует" ;;
  *) echo "usage: od1-reg.sh read|verify|apply|rollback"; exit 2 ;;
esac
