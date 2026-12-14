# E1at (2026-11-12 ~23:50): p1c в DriverStore (52ad1a14), образ pep12c, preset-e1at (БЕЗ kd-правок кода; только точки qcpil8250 sha1 9fb11932 на Auth PAS), один gpu-arm
- Замер TZ-стороны (первый за всю серию), лог E1at-arm.log:
  - [AUTH-ZAP] pas=0xd, GUID c7e8fde3-884c-42c4-8226-bbd6af3e2281 (GFXSUC); ctx+0xd8 = 0x8e000000 (НЕ ноль → путь «ложного успеха без SCM» НЕ сработал); ctx+0x108=1.
  - [AUTH-B02C] w19=0 (w8=e0008001 — не равно → SCM отправляется).
  - [AUTH-B270] запрос {0x0000000102000205, 0xd,…} = PAS_AUTH_AND_RESET, pas 13.
  - [AUTH-B274] IOCTL w0=0, bytes=0x10, out[0]=1, out+8=0x20, ответ resp[0]=1 → успех; [AUTH-B518] итоговый статус 0.
- Вывод [факт по qcpil-стороне]: TZ-вызов auth/reset для ZAP реально уходит и возвращает успех (resp[0]==1; значения resp[1..3] нулевые — смысл «результат TZ» не расшифрован). Гипотеза «ZAP не принят/ложный успех» ОТКЛОНЕНА. TZ-сторона закрыта; зависание SET_SECURE_MODE(0) — на стороне GPU (питание GX/GMU, TSB, SMMU-доступ ZAP-шейдера, SQE).
- Baseline на p1c без правок: IDLE-RET w0=0 (таймаут, WFI+SECURE_MODE 0 в одном submit) — как раньше.
- ВАЖНО по процедуре: к ПК подключён ЧУЖОЙ adb-девайс CLV137BA7CA; debug-cycle.sh использует голый `adb` → перед циклом `export ANDROID_SERIAL=ELISH_SERIAL`. .reboot из kd при state=running не срабатывает (нужен break) — для выхода в Android использовать ssh `shutdown /r /t 0`.
