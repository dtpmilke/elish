# E1ab — DCVS Enable=1 через реестр, 2026-11-12 05:30–05:45

ESP 20d418d3… → b6564d32… (esp-fixed-1112-0529, пользователь), .reboot по «go». Пресет preset-e1ab.kd (30 строк; = E1aa без правки 0x2acbe4). Реестр: HKLM\SOFTWARE\QCOM\Drivers\DxKMD\DCVS\Enable=1 (e1ab/e1ab-reg.ps1; записано по допуску, прочитано обратно). gpu-arm 05:36:49. Сырые: e1ab/kd-arm.log, e1ab/e1ab-ring.bin, e1ab/ring.txt.

## Факты
- [SA-DDI-RET] w0=**c000000d**; кольцо тождественно E1d: 2acc8c ERR 4bf → 29c6d8 → 2941ec 86d c000000d. **Реестр DCVS\Enable драйвер НЕ учитывает** — DCVS читается из ACPI REGR (путь `[ctx+0x198]` / ветка `[cfg+0x18]≠0` → 0x270240).
- Значит DSDT-правка (Enable=One) — единственный штатный путь; в ACPI-референсе (8250_MTP_GPU0.dsl) пакет DCVS полон (Enable, IncreaseFilterBw, DecreaseFilterBw, TargetBusyPct, SampleRate…).
- Подготовлен DSDT: dcvs/DSDT-dcvs1.aml = живой DSDT (436203 б, sha1 026095100669) с байтом 0x61b69: 0→1 и контрольной суммой (байт 0x09: 168→167); отличий ровно 2. Сборка UEFI (build_pepoff.sh, ~10 с) — позже, после проверки, какие стены стоят дальше. Нужно: убедиться, что сборка берёт тот же SSDT и дерево = u1.

## Следующее (E1ac)
Эмуляция Enable=1 в памяти: 0x2aca14 b.ne→nop (построение DCVS-таблицы), 0x2b0fd8 cbz→nop (хвост 0x2b0f00), обе в .catch. Реестровое значение откатано.
