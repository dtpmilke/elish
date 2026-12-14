# `elishpep.sys` — Нативный Windows Processor PEP-драйвер для Xiaomi Pad 5 Pro (`elish`, SM8250-AC)

**Статус:** собран и проверен **локально (offline, unsigned)**. Планшет (`ELISH_SERIAL`), `adb`/`fastboot`/`ssh`/`kd` и `secrets/` не использовались.

## Цель (Этап 3 из `docs/CHECKPOINT-2026-11-22.md`)
Заменить статическое удержание частот (`elishepss` / `elishtsens ThermCtl=1`) на нативный **Windows Processor Power Engine Plugin (PEP)** для Snapdragon 870 (SM8250-AC) при `qcpep EnableProcessorManagement=0`:
- Динамический CPU DVFS через аппаратные домены EPSS (`0x18591000` Silver, `0x18592000` Gold, `0x18593000` Prime).
- Реальные частоты (`300–1805 / 710–2419 / 844–3187 МГц`) в Диспетчере задач через согласованные монотонные счётчики `Delivered` / `Reference`.
- Устранение `Kernel-Processor-Power 54` и переход на `Event 55 PerformanceImplementation = PEP` с гетерогенным ранжированием (`Prime > Gold > Silver`) для планировщика Windows (`SCHEDPOLICY=2`, `SHORTSCHEDPOLICY=2`).
- Встроенное термоограничение по TSENS v2.4 (read-only, логика и пороги `thermal-ctl3`).

---

## Состав файлов (`C:\elish-pc\work\dev\elishpep\`)

| Файл | Назначение |
|---|---|
| `src/elishpep.h` | Контракт структур, адреса EPSS/TSENS, коды IOCTL (`\\.\ElishPep`), параметры реестра |
| `src/elishpep_hw.c` | Маппинг EPSS MMIO, динамический разбор LUT (`L_VAL × 19.2 МГц`) + fallback-таблицы, IRQL-безопасная запись `+0x320`, 1-секундный keepalive с защитой от TOCTOU, read-only TSENS v2.4 с гистерезисом `thermal-ctl3` |
| `src/elishpep_ppm.c` | `PoFxRegisterPluginEx` (`PEP_FLAG_WORKER_CONCURRENCY`, PEPv3), DPM-приём строго `CPU0..CPU7`, все PPM-уведомления (`0x01`, `0x09`, `0x0A`, `0x0B`, `0x0C`, `0x0D`, `0x21`, `0x22..0x28`, `0x29`, `0x2A`, `0x2B`, `0x2C`, `0x2F`), lock-free IRQL-безопасный интегратор `Delivered/Reference` без переполнения 64 бит |
| `src/elishpep_drv.c` | WDM-оболочка (`Root\ElishPep`), `DriverEntry`, Guard от бутлупов, защита от двух писателей EPSS (`elishepss`/`elishtsens`), Admin/SYSTEM-проверка доступа к `\Device\ElishPep` (`SeTokenIsAdmin`), PnP/Power/WMI, таймер 1 с / TSENS 2 с + телеметрия в `Parameters\Status` |
| `src/elishpep.inf` | ARM64 INF (`StartType=0`, `LoadOrderGroup=Core Platform Extensions`, дефолтные параметры) |
| `build.ps1` | Воспроизводимая (`/Brepro`) сборка через `clang.exe` + `lld-link.exe` + WDK `10.0.28000.0` |
| `tests/test_elishpep_logic.c` | Хостовые юнит-тесты алгоритмов (222 проверки, `clang -Wall -Wextra -Werror -O2`) |
| `verify_pe.py` | Верификатор PE32+ ARM64, контрольной суммы, импортов и PDB-символов |
| `out/elishpep.unsigned.sys` | Собранный неподписанный драйвер ARM64 (+ `.pdb`, `.map`, `sha1.txt`, `verify.txt`) |

---

## Результаты сборки и проверок

- **Компиляция:** `clang 21.1.5` (`--driver-mode=cl --target=aarch64-pc-windows-msvc`), `lld-link 21.1.5`, WDK `10.0.28000.2526` — **0 ошибок, 0 предупреждений**.
- **Бинарник:** `out\elishpep.unsigned.sys` — **30 720 байт**.
- **SHA1:** `35f4bc7aadb8fffa0032334cc0b5c8b26311f7b8` (воспроизводимость подтверждена двумя сборками подряд).
- **SHA256:** `1c4488e139445ec3a8a83e16a4c5a920a40c3a8e30f21743b31849c3a61c46b6`.
- **PE32+ / PDB проверка (`verify_pe.py`):** **PASS**
  - `Machine = 0xAA64` (ARM64), `Magic = 0x020B` (PE32+), `Subsystem = 1` (NATIVE), `CheckSum = 0x00011C76`.
  - `CertificateTable = 0 / 0` (неподписанный).
  - Импорты строго `ntoskrnl.exe` (34 импорта, включая `PoFxRegisterPluginEx`, `SeTokenIsAdmin`) и `HAL.dll`.
  - Все ключевые публичные символы (`g_ElishPepConfig`, `g_ElishPepCounters`, `g_ElishPepDomains`, `g_ElishPepCpus`, `g_ElishPepTsens`, `ElishPepPpmRegister`) присутствуют в `out\elishpep.pdb`.
- **Юнит-тесты (`tests/test_elishpep_logic.c`):** **222/222 PASS** (разбор `DeviceId`, LUT/округление, `PERF_SET`/`PERF_SET_STATE`, TSENS `CodeToMilli` + гистерезис + регрессия `case 0`, 64-битный монотонный интегратор счётчиков на `DeltaQpc = 1<<55` и 10 000 случайных переходов).
- **Независимый аудит (`elish-reviewer`):** все замечания (включая обработку `PEP_NOTIFY_PPM_QUERY_DOMAIN_INFO` при `Handle == NULL`, TOCTOU-защиту keepalive, `IRP_MJ_SYSTEM_CONTROL`, `SeTokenIsAdmin`, clamp `SilverPerfScalePct` и проверку `elishtsens\Start != 4`) исправлены.

---

## Параметры реестра (`HKLM\SYSTEM\CurrentControlSet\Services\elishpep\Parameters`)

| Параметр (DWORD) | По умолчанию | Описание |
|---|---:|---|
| `RegisterAsPep` | `1` | `1` — регистрация через `PoFxRegisterPluginEx`; `0` — безопасный режим без PEP |
| `EnableGuard` | `1` | Защита от бутлупа (`Guard=1` до старта, снимается в `0` после 3 успешных тиков) |
| `ThermEnable` | `1` | Встроенный термоконтроль TSENS v2.4 (Silver 85/95°C, Big 75/95°C, 110°C min, −5°C гист.) |
| `UseDiscreteStates` | `1` | `1` — дискретные ступени (`0x29`/`0x2B`); `0` — непрерывный режим (`0x0D`) |
| `EpssKeepalive` | `1` | Раз в 1 с сверять `EPSS +0x320` на случай сброса прошивкой при включении кластера |
| `ForceEpssWrite` | `0` | `0` — не писать в `+0x320`, если активны `elishepss` (`Start!=4`) или `elishtsens` (`Start!=4` и `ThermCtl=1`) |
| `HandleLpi` | `0` | `0` — возвращать `FALSE` на `0x22..0x28` (нативный ACPI `_LPI`/PSCI); `1` — принимать LPI |
| `SilverPerfScalePct` | `100` | Масштаб производительности Silver (`10..1000`, по умолчанию `100` = МГц) |
| `MaxLevelSilver` / `Gold` / `Prime` | `0xFFFFFFFF` | Опциональный потолок индекса LUT по доменам (например, `Prime=19` для 2842 МГц) |

---

## Памятка координатору для будущего деплоя (НЕ выполнялось)

1. **Подпись:** подписать `out\elishpep.unsigned.sys` сертификатом `~/nvtbb-cert2` (как `nvtbb`/`elishtsens`) в отдельный файл `elishpep.sys` и положить рядом с `src\elishpep.inf`.
2. **Подготовка реестра на планшете (до установки):**
   - Проверить `qcpep`: `EnableProcessorManagement = 0` (НЕ ставить `1`!).
   - Проверить `elishepss`: `Start = 4` (Disabled).
   - Перевести `elishtsens`: `ThermCtl = 0` (чтобы `elishtsens` остался read-only телеметрией и не конкурировал с `elishpep` за `EPSS +0x320`).
3. **Первый прогон:** сначала с `RegisterAsPep = 0` (проверить загрузку и `\\.\ElishPep`), затем `RegisterAsPep = 1` (с `EnableGuard = 1` и готовым бэкапом/откатом).
4. **Критерии успеха после загрузки:**
   - В журнале `System`: нет ошибок `Kernel-Processor-Power 54`, есть `Event 55` с `PerformanceImplementation = PEP` и реальными `NominalFrequency` для 8 ядер.
   - В Диспетчере задач: живые меняющиеся частоты и корректная базовая/максимальная частота.
   - В `HKLM\...\Services\elishpep\Parameters\Status`: `Registered = 1`, `CpusRegistered = 8`, `EpssWriterBlocked = 0`, актуальные `SilverFreqMhz / GoldFreqMhz / PrimeFreqMhz` и `SilverTempMc / BigTempMc`.
   - Modern Standby (S0ix) по кнопке питания по-прежнему работает (`Kernel-Power 506 -> 507`).
5. **Откат:** перевести службу `elishpep` в `Start = 4` (или `RegisterAsPep = 0`), вернуть `elishtsens ThermCtl = 1`.
