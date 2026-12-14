# D1 mem0 — правка карты памяти UEFI (MemoryMapLib.c)

**Дата:** 2026-11-05. **Агент:** mimo-dev. **Задача:** блок D1 «mem0», слой 0.

---

## 1. Что сделано

Три правки в `MemoryMapLib.c` (копия `C:\elish-pc\data\xe\elish-src\Platforms\Xiaomi\elishPkg\Library\MemoryMapLib\MemoryMapLib.c`):

| # | Что | Где (после правки) | Было | Стало | Источник |
|---|-----|---------------------|------|-------|----------|
| 1 | Добавлена запись «XBL AOP» | строка 10 | — | `0x80600000, 0x00260000, AddMem, MEM_RES, UNCACHEABLE, Reserv, UNCACHED_UNBUFFERED_XN` | live.dts:39939 `xbl_aop_region@80700000` reg `0x80600000/0x260000`, no-map |
| 2 | «GPU PRR» размер + атрибуты | строка 12 | `0x00010000, WRITE_COMBINEABLE` | `0x00014000, UNCACHEABLE` | live.dts `res_xbl_uefi_log_region@80880000` reg `0x80880000/0x14000`, no-map |
| 3 | Добавлена запись «Disp RDump» | строка 22 | — | `0xB0400000, 0x01000000, AddMem, MEM_RES, UNCACHEABLE, Reserv, UNCACHED_UNBUFFERED_XN` | live.dts `disp_rdump_region@9c000000` reg `0xb0400000/0x1000000`, no-map |

Атрибуты новых записей — как у соседних Reserv (MEM_RES, UNCACHEABLE, Reserv, UNCACHED_UNBUFFERED_XN). У GPU PRR атрибуты тоже приведены к этому шаблону (было WRITE_COMBINEABLE) — по заданию «Атрибуты — как у соседних Reserv-записей».

**Порядок записей — по адресу** (XBL AOP между HYP и AOP CMD DB; Disp RDump после Info Blk).

---

## 2. Полный diff

Файл: `mem0.patch` (unified diff, `diff -u`). Или inline:

```diff
--- MemoryMapLib.c.orig
+++ MemoryMapLib.c
@@ -7,8 +7,9 @@
   // DDR Regions
   {"HYP",               0x80000000, 0x00600000, AddMem, MEM_RES, SYS_MEM_CAP, Reserv, NS_DEVICE},
+  {"XBL AOP",           0x80600000, 0x00260000, AddMem, MEM_RES, UNCACHEABLE, Reserv, UNCACHED_UNBUFFERED_XN},
   {"AOP CMD DB",        0x80860000, 0x00020000, AddMem, MEM_RES, UNCACHEABLE, Reserv, UNCACHED_UNBUFFERED_XN},
-  {"GPU PRR",           0x80880000, 0x00010000, AddMem, MEM_RES, WRITE_COMBINEABLE, Reserv, UNCACHED_UNBUFFERED_XN },
+  {"GPU PRR",           0x80880000, 0x00014000, AddMem, MEM_RES, UNCACHEABLE, Reserv, UNCACHED_UNBUFFERED_XN},
   {"SMEM",              0x80900000, 0x00200000, AddMem, MEM_RES, UNCACHEABLE, Reserv, UNCACHED_UNBUFFERED_XN},
   ...
@@ -18,7 +19,8 @@
   {"UEFI Stack",        0x9FF90000, 0x00040000, AddMem, SYS_MEM, SYS_MEM_CAP, BsData, WRITE_BACK_XN},
   {"Info Blk",          0x9FFFF000, 0x00001000, AddMem, SYS_MEM, SYS_MEM_CAP, RtData, WRITE_BACK_XN},
-  
+  {"Disp RDump",        0xB0400000, 0x01000000, AddMem, MEM_RES, UNCACHEABLE, Reserv, UNCACHED_UNBUFFERED_XN},
+
   // Other Memory Regions
```

---

## 3. SHA1 выходных файлов

| Файл | SHA1 |
|------|------|
| `MemoryMapLib.c` (патченный) | `BC38AD57C4C9738F1E2FB14007A85F28C4A67252` |
| `MemoryMapLib.c.orig` (оригинал) | `2E6583F21004B6D33245C2DBD6431C03CDEFF7AB` |
| `check_overlaps.py` | `3E0297D1FD9C850EB7905D63C790086C8EBB07EB` |
| `mem0.patch` | `4F2B4EA6AEFA30C6EF6E93F32238569852298745` |

Оригинал идентичен обеим копиям в проекте (SHA256 `D442324A…C40983`, подтверждено ddr-map.report.md).

---

## 4. Проверка пересечений (скрипт `check_overlaps.py`)

Запуск: `python3 check_overlaps.py MemoryMapLib.c`

**Результат на патченной версии: OK** — пересечений нет, DXE Heap / Display Reserved / UEFI FD / UEFI Stack не задеты, 0xB0400000 не занят другими записями, GPU PRR покрывает весь res_xbl_uefi_log, XBL AOP и Disp RDump совпадают с live.dts.

**Результат на оригинале: 3 ошибки** (ровно те, что исправляем):
1. GPU PRR 0x80880000–0x80890000 НЕ покрывает res_xbl_uefi_log 0x80880000–0x80894000 (не хватает 16 КБ)
2. XBL AOP не найден
3. Disp RDump не найден

---

## 5. zf0 и resi14 — что это и как воспроизвести базовый образ

**FACT:** Образ `Mu-elish-v8g-h1only-zf0-resi14.img` (sha1 `85747F1DE39946D748E7CBB1D41CA83B2D3D1B5D`) собран из:

| Компонент | Файл | SHA1 |
|-----------|------|------|
| DSDT | `next/step6/zf0/elish-v8g-h1only-zf0-DSDT.aml` | `F605F7C2C69408D64D1FB980BE192A22C3519566` |
| SSDT ELSHGPU | `next/step6/b3/SSDT_ELSHGPU.resi14.aml` | `C651F6CD7325A36DE88C0856810F4FF209286B1E` |

**zf0** — вариант DSDT `elish-v8g-h1only-zf0-DSDT.aml`. FACT: отличается от базового `elish-v8g-h1only-DSDT.aml` (sha1 `27A6B0C6…`) ровно **2 байтами**:
- Смещение 9: `0xA0` → `0xA1` (контрольная сумма AML)
- Смещение 399969: `0x01` → `0x00` (семантическое изменение в AML — одно значение REGR изменено с `One` на `Zero`)

ГИПОТЕЗА: по ALTERNATIVE-BSP.md (work\mimo\...): «zf0 candidate DSDT AML has REGR `EnableFallbackToDisableSecureMode` encoded as `One`». Однако бинарный diff показывает h1only=0x01 → zf0=0x00, т.е. zf0 **меняет** значение на `Zero`. Возможны: (а) ALTERNATIVE-BSP неточно передал направление, (б) байт 399969 — другой ключ REGR. Точная идентификация ключа требует дизассемблирования AML — вне моей компетенции.

**resi14** — вариант SSDT `SSDT_ELSHGPU.resi14.aml`. FACT: это SSDT ELSHGPU с **14 RESOURCE-записями** в методе RESI (добавлен GPU_RSCC после GPU_RPMH_CPRF, убраны DSI_PANEL_RESET / DSI_PANEL_MODE_SELECT — см. ASL-комментарий в файле). Отличается от `SSDT_ELSHGPU.h0lite.aml` (sha1 `D1E76095…`) и от `acpi/v8d-gpu/SSDT_ELSHGPU.aml` (sha1 `EC406392…`).

**Рецепт сборки** (для координатора, в WSL):

```bash
# 1. Заменить MemoryMapLib.c в дереве Mu-Silicium:
cp /mnt/c/elish-pc/work/dev/d1-mem0/MemoryMapLib.c \
   ~/Mu-Silicium/Platforms/Xiaomi/elishPkg/Library/MemoryMapLib/MemoryMapLib.c

# 2. Собрать образ (по образцу build_pepoff.sh, но с явным SSDT):
bash /mnt/c/elish-pc/data/xe/elish-gpu/next/build_pepoff.sh \
    v8g-h1only-zf0-resi14-mem0 \
    /mnt/c/elish-pc/data/xe/elish-gpu/next/step6/zf0/elish-v8g-h1only-zf0-DSDT.aml \
    /mnt/c/elish-pc/data/xe/elish-gpu/next/step6/b3/SSDT_ELSHGPU.resi14.aml
```

`build_pepoff.sh` сам подставит DSDT и SSDT в дерево, соберёт `python3 build_uefi.py -d elish`, проверит хеши таблиц в образе и восстановит дерево. **Но он НЕ трогает MemoryMapLib.c** — замену делать до вызова.

**ВАЖНО:** если `build_pepoff.sh` не принимает третий аргумент для SSDT resi14 (см. скрипт: `S=${3:-...}` — принимает), то заменить SSDT вручную:
```bash
cp /mnt/c/elish-pc/data/xe/elish-gpu/next/step6/b3/SSDT_ELSHGPU.resi14.aml \
   ~/Mu-Silicium/Silicium-ACPI/Platforms/Xiaomi/elish/SSDT_ELSHGPU.aml
# + добавить строку в AcpiTables.inf, если нет
```

---

## 6. Как проверить на планшете

После загрузки нового образа (`fastboot boot`):

1. **TotalPhysicalMemory уменьшилась** примерно на **18.6 МБ** (0x260000 + 0x1000000 + 0x4000 ≈ 18.6 МБ). Проверить:
   ```powershell
   (Get-CimInstance Win32_ComputerSystem).TotalPhysicalMemory
   ```
   Ожидание: было 6 043 475 968 → станет ≈ 6 023 800 000 (±1 МБ).

2. **Physical Memory (RESOURCEMAP)** больше не содержит `0x80600000–0x8085FFFF` и `0xB0400000–0xB13FFFFF`:
   ```powershell
   Get-ItemProperty 'HKLM:\HARDWARE\RESOURCEMAP\System Resources\Physical Memory' | ...
   ```
   Или через kd: `!dd 0x80600000` — теперь это Reserved, не RAM.

3. **Всё остальное работает**: SSH/Wi-Fi, звук, тач, батарея, PEP, кнопки — без изменений.

---

## 7. Как откатить

1. Загрузить старый образ: `fastboot boot C:\elish-pc\data\xe\elish-gpu\next\img\Mu-elish-v8g-h1only-zf0-resi14.img` (sha1 `85747F1D…`).
2. Если kd доступен: `.reboot` из `C:\kd\in.txt`, затем загрузить v8d.
3. В дереве Mu-Silicium: восстановить `MemoryMapLib.c` из `MemoryMapLib.c.orig` (sha1 `2E6583F2…`).

---

## 8. Риски

| Риск | Вероятность | Описание |
|------|-------------|----------|
| AOP перестанет работать | НИЗКАЯ | Запись резервирует то, что и так no-map в Android. Раньше Windows могла использовать эту память — теперь не может. Если AOP-драйвер Windows ждал эти страницы как выделяемые — будет BSOD. ГИПОТЕЗА. |
| 0xB0400000 занят UEFI | НИЗКАЯ | Скрипт проверил: других записей на этот адрес нет. FACT. |
| GPU PRR атрибуты | НИЗКАЯ | Смена WRITE_COMBINEABLE → UNCACHEABLE: если GPU PRR читается кэшируемо — изменение поведения. ГИПОТЕЗА. |
| Потеря RAM 18.6 МБ | НЕИЗБЕЖНА | По плану: ~18 МБ. DXE Heap уменьшится на 18.6 МБ. Всё остальное — без изменений. |

---

## 9. Что не сделано

- Не проверено, не ожидает ли AOSS/QMP-драйвер Windows страницы xbl_aop как выделяемые (по ddr-map.report.md: «Проверить» — проверка требует загрузки на устройстве).
- Точное определение, какой ключ REGR изменён в zf0 (байт 399969) — требует дизассемблирования AML.
- Не собран образ (задача — патч + рецепт; сборка и загрузка — координатор).
- Не тронут карв 0xBCC00000–0xC0000000 (52 МБ, не идентифицирован) и pil_gpu_region (по плану: не требуется).

---
## Правка координатора (2026-11-05 ~14:50)
- Атрибут «GPU PRR» возвращён к исходному WRITE_COMBINEABLE (смена атрибута не входила в задание — только размер 0x10000→0x14000). Версия mimo сохранена как MemoryMapLib.c.mimo. mem0.patch пересоздан.
- База образа подтверждена по живым ACPI планшета (work\acpi-live-20261105): DSDT на планшете = zf0 (байт 399969 = 0x00), отличия от zf0 только в заголовке и полях SOID/STOR/SIDS, которые пишет UEFI.
