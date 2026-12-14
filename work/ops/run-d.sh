#!/usr/bin/env bash
# run-d.sh — полный цикл прогона D: Start=3 + kd-bootsequence -> reboot -> kd-attach
# -> ловля ModLoad qcdxkm8250 -> пробы d1-probe.kd -> сбор маркеров.
# Каждый шаг печатает одну строку статуса; при неудаче останавливается.
set -u
KEY=/c/elish-pc/secrets/elish_ed25519
SSH="ssh -o HostKeyAlias=192.0.2.1 -o ConnectTimeout=6 -i $KEY user@192.0.2.1"
ADB="C:/Users/localuser/AppData/Local/Microsoft/WinGet/Packages/Google.PlatformTools_Microsoft.Winget.Source_8wekyb3d8bbwe/platform-tools/adb.exe"
FB="C:/Users/localuser/AppData/Local/Microsoft/WinGet/Packages/Google.PlatformTools_Microsoft.Winget.Source_8wekyb3d8bbwe/platform-tools/fastboot.exe"
IMG="C:/elish-pc/data/xe/elish-gpu/next/img/Mu-elish-v8g-zf0-resi14-mem0-ur20-lpiS3-u1.img"
LOG=/c/kd/out.log
SER=ELISH_SERIAL
STEP="${1:-all}"; KD="${2:-C:\\kd\\d1-probe.kd}"; MK="${3:-D}"
cd /c/elish-pc || exit 1

say() { echo "[$(date +%H:%M:%S)] $*"; }

case "$STEP" in
  os)
    a=$("$ADB" devices | grep -c $SER)
    f=$("$FB" devices | grep -c $SER)
    if $SSH 'echo alive' >/dev/null 2>&1; then echo "OS=WINDOWS (ssh up, adb=$a fb=$f)"
    elif [ "$f" -gt 0 ]; then echo "OS=FASTBOOT"
    elif [ "$a" -gt 0 ]; then echo "OS=ANDROID"
    else echo "OS=UNKNOWN (no ssh/adb/fastboot)"; fi
    ;;
  prep)
    $SSH 'powershell -NoProfile -ExecutionPolicy Bypass -File C:\elish\pkg\set_start3.ps1' 2>/dev/null | tr -d '\000' | grep -a -v '^\*\*' | tail -1
    $SSH 'type C:\elish\pkg\start3.txt' 2>/dev/null | tr -d '\000' | grep -a -i "Start after"
    $SSH 'powershell -NoProfile -ExecutionPolicy Bypass -File C:\elish\pkg\seq-only.ps1' 2>/dev/null | tr -d '\000' | grep -a -v '^\*\*' | tail -2
    ;;
  reboot)
    $SSH 'shutdown /r /t 0 /f' >/dev/null 2>&1
    for i in $(seq 1 24); do
      sleep 5
      if ! $SSH 'echo alive' >/dev/null 2>&1; then say "host DOWN after $((i*5))s"; break; fi
    done
    powershell -NoProfile -ExecutionPolicy Bypass -File work/ops/fresh-kd.ps1 2>/dev/null | tr -d '\000' | tail -1
    ;;
  boot)
    for i in $(seq 1 60); do
      sleep 5
      if [ "$("$FB" devices | grep -c $SER)" -gt 0 ]; then say "fastboot after $((i*5))s"; break; fi
      if [ "$("$ADB" devices | grep -c $SER)" -gt 0 ]; then
        say "adb after $((i*5))s -> reboot bootloader"
        "$ADB" -s $SER reboot bootloader >/dev/null 2>&1
        sleep 12
        break
      fi
    done
    "$FB" devices | tr -d '\r'
    "$FB" -s $SER boot "$IMG" 2>&1 | tail -2
    ;;
  catch)
    for i in $(seq 1 60); do
      sleep 5
      if grep -a -q "System Uptime: 0 days 0:00:0" "$LOG"; then say "kd break after $((i*5))s"; break; fi
    done
    work/ops/kd-cmd.sh 'bc *' 20 | tail -2
    work/ops/kd-cmd.sh 'sxd ld; sxd ud; sxd iml' 20 | tail -2
    work/ops/kd-cmd.sh 'sxe ld:qcdxkm8250' 20 | tail -2
    (powershell -NoProfile -ExecutionPolicy Bypass -File tools/kd/kd-send.ps1 -Continue -TimeoutSeconds 15 >/dev/null 2>&1 &)
    for i in $(seq 1 60); do
      sleep 5
      if grep -a -q "ModLoad:.*qcdxkm8250" "$LOG"; then say "ModLoad after $((i*5))s"; break; fi
    done
    ;;
  probes)
    work/ops/kd-cmd.sh 'lm m qcdxkm8250' 20 | grep -a "qcdxkm8250"
    BASE=$(grep -a "qcdxkm8250" "$LOG" | tail -1 | awk '{print $1}' | tr -d '`')
    say "base=$BASE"
    [ -z "$BASE" ] && { echo "NO BASE"; exit 1; }
    powershell -NoProfile -ExecutionPolicy Bypass -File work/ops/kd-send-probe.ps1 -KdFile "$KD" -Base "$BASE" -TimeoutSeconds 40 2>&1 | tr -d '\000' | grep -a "state=\|ALL-SENT"
    ;;
  collect)
    (powershell -NoProfile -ExecutionPolicy Bypass -File tools/kd/kd-send.ps1 -Continue -TimeoutSeconds 15 >/dev/null 2>&1 &)
    for i in $(seq 1 36); do
      sleep 5
      n=$(grep -a -c "^\[$MK-" "$LOG")
      if [ "$n" -ge 2 ]; then say "markers=$n after $((i*5))s"; break; fi
    done
    grep -a -n "^\[$MK-" "$LOG" | cut -c1-60
    ;;
  *)
    echo "usage: run-d.sh prep|reboot|boot|catch|probes|collect"; exit 2;;
esac
exit 0
