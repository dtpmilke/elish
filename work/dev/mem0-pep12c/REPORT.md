# mem0 возвращён в рабочую базу UEFI (2026-11-15)

**Образ:** `work/dev/mem0-pep12c/out/Mu-elish-dcvs1-pep12c-soid3-mem0.img`, 2 000 896 Б, **sha1 3b33fb4a6641d300bca4ed5b32a71259d9273531**. На планшете НЕ проверялся.
**Одна переменная** относительно e3a1ea06 (pep12c-soid3): `MemoryMapLib.c` ← `work/dev/d1-mem0/MemoryMapLib.c` (sha1 ee087782, принят пользователем 2026-11-05, CHECKPOINT:166–168). Применённый diff — `out/mem0-applied.diff`:
- + `XBL AOP` 0x80600000/0x260000 (Reserv, UNCACHEABLE);
- `GPU PRR` 0x10000 → 0x14000 (атрибуты WRITE_COMBINEABLE без изменений; REPORT d1-mem0 §1 п.2 про UNCACHEABLE неточен — в принятом файле и mem0.patch WC);
- + `Disp RDump` 0xB0400000/0x1000000 (Reserv, UNCACHEABLE).
Ожидаемо на планшете: TotalPhysicalMemory меньше на 0x1264000 (как 05.11: 6043475968 → 6024192000).

## Сборка
`build-mem0-pep12c.sh` (WSL, изолированная копия `~/elish-mem0.19Hkcb5V`, рабочее дерево `~/Mu-Silicium` не менялось). Гейты: HEAD 4bd8ae83; e3a1ea06 = ~/Mu-Silicium/Mu-elish.img; mem0 ee087782; в дереве `.orig` 2e6583f2. Входы как у e3a1ea06: elishPkg, elish.toml, elish.dtb, Binaries/elish, ACPI elish, SOID-фикс AcpiTableUpdate.c, DSDT-h0on.aml, SSDT_pep12c.aml. Логи `out/build-{control,mem0}.log`.

## Проверка
- Сборка не воспроизводится побайтно (сжатый FV): контроль без правки (`out/Mu-elish-control-pep12c-soid3.img` de8689b2) ≠ e3a1ea06 на 992 910 Б. Поэтому сравнение по несжатым FFS (`cmp-ffs.sh`): база `~/Mu-Silicium/Build` (сборка e3a1ea06) против mem0-сборки — 127 общих модулей, состав тот же; различаются только **Sec, SimpleFbDxe, BdsDxe** (все три линкуют MemoryMapLib, в mem0 содержат «Disp RDump», в базе — нет) и **SmBiosTableDxe 2 байта** = дата сборки в строке версии (11/03 → 11/15, `cmp-smbios.sh`). ACPI-модуль не изменился.
- [г] Наличие в e3a1ea06 строки «GPU PRR» без «XBL AOP»/«Disp RDump» подтверждено ранее распаковкой soid2 (аудит A); теперь — прямым сравнением FFS.

## Загрузка (решает координатор/пользователь)
`bash tools/boot/debug-cycle.sh <preset.kd> C:/elish-pc/tools/boot/boot-pep12c-mem0.sh` — как штатный цикл, только образ (гейт 3b33fb4a). Откат — тот же цикл с `boot-pep12c.sh` (e3a1ea06); fastboot boot не пишет разделы.
Критерии: Windows грузится; `TotalPhysicalMemory` = 6024192000 (или −0x1264000 от текущего); fw.ps1 SOID 0x164 / DM0H True; Wi-Fi; после gpu-arm картинка K81; D3D11 draw/readback. Наблюдение для TDR (вторичное): время до первого сброса в простое vs 4–12 мин на e3a1ea06 — не одна загрузка, вывод только при явной разнице.
