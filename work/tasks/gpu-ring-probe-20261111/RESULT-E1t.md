# E1t — зонды возвратов в ADAPTER_DISPLAY::CreateDisplayCore, 2026-11-12 03:34–03:50

ESP 020aed03… → fadb2a6c… (esp-fixed-1112-0323, пользователь). Пресет preset-e1t.kd (38 строк, отправлен инлайн-циклом сразу после начальной остановки — с первого раза, rc=0). gpu-arm 03:40:20 → ssh-вызов завис (rc=124, 250 с), цель в target_fatal.
Сырые: e1t/kd-arm.log, e1t/fatal-20261112-034309-boot1.txt.

## Факты
1. [DDI-ADD] → [DDI-START] → [PATCH] → [IDLE-RET] w0=1 → **BSOD 0x124 (SError, Arg1=0x12)**. [SKIP-B3] не было.
2. В выводе kd: «You have attempted to enable 34 KD breakpoints, which exceeds the currently supported limit of 32» — **лимит kd 32 точки**; 33 статических bu + динамический bp внутри [PATCH] → SKIP-B3 проигнорирована → блок 3 (видео) не погашен → SError (как E1f).
3. Зонды CreateDisplayCore и др. результата не дали (до них не дошли).

## Урок
Не более ~32 точек одновременно (включая одноразовые `bp /1 @lr` и динамические в действиях). Прежние пресеты E1s и ранее укладывались.

## Состояние
Цель в target_fatal (0x124) — нужен .reboot (-AllowDanger, по просьбе пользователя) или ручной сброс. Start=4, DxKMD\VIDEO пуст.
E1u = E1t без второстепенных точек (SECMODE-EMIT, T1/H4, QCS/QDD, ENUM-FAIL, SA-FAILED, PNP/REPORT/ACTIVE/FINAL, DQAI).
