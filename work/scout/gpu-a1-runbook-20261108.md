# RUNBOOK A1 — установка qcdx s4a-P1b (45531e88) под kd и дамп CP/ROQ

**Дата:** 2026-11-08 (v2 — правки координатора: идентификация устройства elish/Pro, актуальный SSH-доступ, preflight 0.10, живые факты устройства 2026-11-08, сломанный bcdedit).
**Исполнитель:** координатор (kd), по `docs/PLAN-2026-11-08.md` §2 Этап A, задача A1 (стр. 89). Правила этапа — `docs/PLAN-2026-11-08.md:94`.

**Цель A1:** подписанный P1b (s4a + ME_INIT под kgsl A650) ставится в DriverStore, запускается под kd; дамп CP-ring (`ctx+0x12d8`), init-list (`ctx+0x1510`) и ROQ-регистров на таймауте. Критерий — `docs/PLAN-2026-11-08.md:89`: «CP проходит ME_INIT (ROQ RPTR=WPTR) или новый стоп с данными».

---

## 0. Предусловия (чек-лист; не выполнено — СТОП)

| # | Условие | Источник |
|---|---|---|
| 0.1 | Устройство: **Xiaomi Pad 5 Pro (elish, SM8250-AC, Adreno 650)**, Windows 11 ARM64, слот **a**, образ `data\xe\elish-gpu\next\img\Mu-elish-v8g-zf0-resi14-mem0-ur20-lpiS3-u1.img`. Доступ: ssh пользователь **user** (REDACTED\user; `admin` — Permission denied), ключ `C:\elish-pc\secrets\elish_ed25519`, HostKeyAlias `192.0.2.1`; IP плавает по DHCP (2026-11-08: `192.0.2.1`) — искать скриптом `scan_ssh.py` (порт 22 по 192.0.2.1/24); ssh из **Bash** | `docs\CHECKPOINT.md:367,369`; `docs\COMMANDS.md:104` |
| 0.2 | qcpep = **merged E5048729** (не 319E01E9); GFXSUC = E4 `{0x1000, 0x86820000, 0x1000}` | `docs\CHECKPOINT.md:357,358,368` |
| 0.3 | Sibling ZAP `qcdxkmsuc8280.mbn` (sha1 `60172E9E…`) лежит рядом с `.sys` в DriverStore | `work\dev\gpu-prep-acpi\deploy-manifest.md:21,138`; `docs\CHECKPOINT.md:357` |
| 0.4 | elishgpu переустановлен: StageB=1, Guard=0, ConfigFlags=0 | `docs\CHECKPOINT.md:394` |
| 0.5 | QCDX сейчас **Start=4** (CM_PROB_DISABLED_SERVICE, Code 32) — то есть драйвер не загружен | `docs\CHECKPOINT.md:395`; факт устройства 2026-11-08 |
| 0.6 | Подписанный P1b: `work\dev\signed\qcdxkm8250-s4a-p1b.sys`, sha1 `45531e8841dcce0fa593c2fa3ad43263076a2caa` (перепроверено `sha1sum` 2026-11-08) | `work\dev\signed\SIGNED.md:60`; `work\dev\gpu-qcdx-p1b\PROGRESS.md:24` |
| 0.7 | Оригинал s4a: sha1 `460A6ADB796E9CB3CC41595AF2AA985FE90E14F0`, sha256 `1B88C001…`; на устройстве сейчас именно он (факт 2026-11-08, sha1-префикс `460a6adb`) | `work\dev\gpu-prep-acpi\deploy-manifest.md:20` |
| 0.8 | kd свежий, отладочная загрузка по `docs\COMMANDS.md` §2/§3b; **не убивать kd у живой отладочной загрузки**. **`bcdedit` по SSH сломан** («externally altered», ESP на USB-стике) → kd-загрузка ТОЛЬКО офлайн-деплоем BCD (deploy_v2 сделан) + `boot-once-with-kd` — нужен физический доступ/fastboot | `docs\COMMANDS.md:59-79,90-97` |
| 0.9 | Только RAM в kd: **без `!dd` физпамяти** (WHEA 0x124); не более 2× `ba e4`, остальное `bp` | `docs\CHECKPOINT.md:386`; `docs\COMMANDS.md:75` |
| 0.10 | **Preflight на устройстве (перед §1):** перепроверить 0.2 и 0.4 живьём — qcpep = E5048729 (`pnputil /enum-drivers`), elishgpu StageB=1/Guard=0/ConfigFlags=0 (реестр `HKLM\SYSTEM\CurrentControlSet\Services\elishgpu`), sha1 текущего `qcdxkm8250.sys` = `460A6ADB…` (§2.3). Не сошлось — СТОП, разбор | `work\scout\drivers-health-20261108.md`; `docs\CHECKPOINT.md:357,394` |

---

## 1. Включение сервиса QCDX (Start=3)

Служба называется **QCDX** (`docs\GPU-BRINGUP-V2.md:361`; INF: `AddService = QCDX` — `data\xe\elish-gpu\work\inf\qcdx8250.inf:336,348`).

```powershell
Set-ItemProperty -Path "HKLM:\SYSTEM\CurrentControlSet\Services\QCDX" -Name "Start" -Value 3 -Type DWord
```
— `work\dev\gpu-prep-acpi\deploy-manifest.md:146`. Альтернатива: `sc config QCDX start= demand` (то же значение, demand).

Обязательно: read-back (`Get-ItemProperty …\Start` == 3) и сброс ключа на диск (`RegFlushKey` / `Write-VolumeCache -DriveLetter C`) — `docs\COMMANDS.md:114`.
Откат этого шага: `Start=4` (см. §6).

---

## 2. Замена драйвера в DriverStore на подписанный P1b

Порядок: сначала проверки, потом бэкап, потом замена. Действовать по процедуре §4 `docs\COMMANDS.md:108` («rename + grant на папку») и по готовому образцу `work\dev\pack1\qcpep-install.ps1:14-26` / `pack-install.ps1:121-131`.

1. **Проверить новый файл:** sha1 = `45531e8841dcce0fa593c2fa3ad43263076a2caa`; Authenticode = Valid (`docs\COMMANDS.md:114`).
2. **Найти фактический путь** в DriverStore: `pnputil /enum-drivers` → `qcdx8250.inf` →
   `C:\Windows\System32\DriverStore\FileRepository\qcdx8250.inf_arm64_a5505ccbf9897acf\qcdxkm8250.sys`
   (путь подтверждён живым дампом устройства 2026-11-08 — `work\scout\device-problems-20261108.txt`).
3. **Проверить текущий файл:** sha1 должен быть `460A6ADB796E9CB3CC41595AF2AA985FE90E14F0` (s4a). Иначе — СТОП (не тот драйвер, откат не определён).
4. **Бэкап оригинала:** `Copy-Item $dst C:\elish\gpu\backup\p1b-20261108\qcdxkm8250.460a6adb.sys` + сверка sha1 бэкапа (образец `qcpep-install.ps1:16-20`).
5. **Rename старого:** `Rename-Item -LiteralPath $dst -NewName "qcdxkm8250.sys.pre-p1b-<ts>"`. При отказе — `takeown.exe /f $dir /a` + `icacls.exe $dir /grant '*S-1-5-32-544:(OI)(CI)F'` и повтор (`pack-install.ps1:121-125`; `qcpep-install.ps1:14`; `docs\COMMANDS.md:108`).
6. **Копия нового:** `Copy-Item $new $dst -Force`; проверить sha1 на месте = `45531e88…`; `Write-VolumeCache -DriveLetter C` (`qcpep-install.ps1:21-26`).
7. **Проверить sibling** `qcdxkmsuc8280.mbn` рядом (0.3; `deploy-manifest.md:138`).

> Замена выполняется при Start=4/не загруженном драйвере — это нормально, новый файл подхватится при следующем старте устройства. Не запускать `pnputil /restart-device` для питания/GPU в обход kd (`docs\COMMANDS.md:109`).

---

## 3. Загрузка под kd и kd-последовательность дампа

1. **Свежий kd** по `docs\COMMANDS.md` §2 (kill/ротация out.log/удаление in.txt → `Start-Process kdwrap.ps1`).
2. **Отладочная загрузка** по §3b: `seq-only.ps1` → `shutdown /r /t 0` → kd → `fastboot boot <img>` → ждать `DebugService2`/`System Uptime` → в `C:\kd\in.txt`: `bc *; sxd ld; sxd ud; sxd iml`, отдельной строкой `g` (`docs\COMMANDS.md:90-97`).
3. **Ставить bu на ПЕРВОЙ остановке, до загрузки qcdx** — после первой загрузки модуля bu на повторных `restart-device` не привязываются (`docs\CHECKPOINT.md:404`).

Скрипт для `C:\kd\in.txt` (восстановлен по `gpu5.kd` из summary скаута; оффсеты — дословно):

```
bc *
sxd ld; sxd ud; sxd iml
bu qcdxkm8250+0x1d194 ".echo [H4-TIMEOUT]; r w0; r w1; r w19; r w24; r x20; r x21; r x23; dd @sp+0x10 L1; r $t0=poi(@sp+0x30); .echo [CTX]; dq @$t0+0x1370 L1; dq @$t0+0x1378 L1; dq poi(@$t0+0x1378) L1; dq @$t0+0x12c8 L1; dq @$t0+0x12d0 L1; dq @$t0+0x12d8 L1; dd @$t0+0x1078 L2; dd @$t0+0x1130 L2; dd @$t0+0x1138 L2; dd @$t0+0x19d8 L2; dq @$t0+0x1508 L1; dq @$t0+0x1510 L1; .echo [MMIO]; dd @x20+0x840 L1; dd @x20+0x2090 L1; dd @x20+0x2094 L1; dd @x20+0x24e4 L1; dd @x20+0x24e8 L1; dd @x20+0x2520 L1; dd @x20+0x2308 L1; dd @x20+0x24a8 L1; dd @x20+0x24b4 L1; dd @x20+0x2284 L2; dd @x20+0x20c0 L2; dd @x20+0x230c L1; dd @x20+0x2634 L1; dd @x20+0x2048 L1; dq poi(@$t0+0x12d8) L28; .writemem C:\kd\cp-ring-p1b.bin poi(@$t0+0x12d8) L?0x2800; .writemem C:\kd\inlist-p1b.bin poi(@$t0+0x1510) L?0x230; .echo DUMPED; g"
```

Ключевые точки дампа:
- `ctx+0x12d8` — настоящий CP-ring (`dq … L28` + `.writemem cp-ring-p1b.bin`);
- `ctx+0x1510` — init-list (`.writemem inlist-p1b.bin`);
- `ctx+0x12c8/0x12d0/0x12d8`, `+0x1078`, `+0x1130` (core-id), `+0x1138` (chipid/model), `+0x19d8` (list_length);
- ROQ/MMIO: `0x24E4` = **CP_ROQ_RB_STAT** (RPTR/WPTR), `0x24E8`, `0x2520` = **CP_ROQ_AVAIL_RB**, `0x2308/0x24A8/0x24B4/0x2284`, `0x20C0` = CP_SQE_INSTR_BASE, `0x230C` = CP_MEM_POOL_SIZE, `0x2634`, `0x2048`; плюс `0x840` RBBM_STATUS, `0x2090` CP_PROTECT_STATUS, `0x2094` CP_STATUS_1 — имена/значения см. `docs\CHECKPOINT.md:410-418`.

4. **Триггер старта устройства:**
   ```
   pnputil /restart-device "ACPI\VEN_QCOM&DEV_253A&SUBSYS_MTP08250&REV_011E\0"
   ```
   (ИМЕННО такой InstanceId — `docs\CHECKPOINT.md:395`; в `deploy-manifest.md:150` указано сокращённо `ACPI\QCOM253A\0` — использовать полный). Затем в kd `g`.
5. Ждать `[H4-TIMEOUT]` (500 000 итераций loop2 ≈ 5 с: `docs\CHECKPOINT.md:405`).

---

## 4. Критерии успеха

| # | Критерий | Источник |
|---|---|---|
| 4.1 | **CP проходит ME_INIT:** `CP_ROQ_RB_STAT (0x24E4)` → **RPTR = WPTR**. База (s4a): `0x00280001` → RPTR=1, WPTR=0x28=40, т.е. CP застрял на 1-м dword; успех P1b = RPTR дошёл до WPTR (CP съел все 40 dword ROQ) | `docs\CHECKPOINT.md:417`; `docs\PLAN-2026-11-08.md:89` |
| 4.2 | CP-фронтенд вычитал ring: `CP_RB_RPTR (0x2018) == CP_RB_WPTR (0x201c) == 0x25` | `docs\CHECKPOINT.md:411` |
| 4.3 | **Различение теорий CP_PROTECT vs формат:** `CP_PROTECT_STATUS (0x2090) == 0` → теория CP_PROTECT ослаблена, приоритет — формат ME_INIT (P1b подтверждён); `≠ 0` → приоритет CP_PROTECT (`CNTL 0x213c`, `ctx+0x1138`) | `work\scout\gpu-triage-20261108.md:119,148`; `docs\CHECKPOINT.md:410` |
| 4.4 | Аппаратных ошибок нет: `CP_INTERRUPT_STATUS (0x208C)=0`, `CP_HW_FAULT (0x2084)=0`, `RBBM_STATUS3 (0x84c)=0`, `RBBM_INT_0 (0x804)=0` | `docs\CHECKPOINT.md:410,418` |
| 4.5 | Если CP прошёл ME_INIT, но loop2 всё ещё таймаутит (`0x1e72`) — это **«новый стоп с данными» = успех A1** (P1b сдвинул стену); разбор — задача A2 | `docs\PLAN-2026-11-08.md:89,90` |
| 4.6 | Опционально после прогона: `!devnode 0 1 ACPI\QCOM253A\0`, `dxdiag /t`, `Win32_VideoController` (это уже A4) | `docs\CHECKPOINT.md:396` |

---

## 5. Точки STOP (прервать и откатить)

| # | Условие | Источник |
|---|---|---|
| 5.1 | Нет начального break kd за ~30 с → связь потеряна, не продолжать вслепую | `docs\COMMANDS.md:72-73` |
| 5.2 | BSOD / зависание / `0xFFFFFFFF` → откат, разбор последней kd-точки | `docs\GPU-BRINGUP-V2.md:216` |
| 5.3 | Любая попытка `!dd` физпамяти — запрещена (WHEA 0x124) | `docs\CHECKPOINT.md:386`; `docs\COMMANDS.md:75` |
| 5.4 | Не убивать kd у живой отладочной загрузки (BSOD 0x109) | `docs\COMMANDS.md:77` |
| 5.5 | `[H4-TIMEOUT]` не сработал за >30 с → стоп; проверить `lm m qcdxkm8250` (база) и sha1 образа | `docs\COMMANDS.md:74`; `docs\CHECKPOINT.md:405` |
| 5.6 | Текущий `.sys` в DriverStore ≠ `460A6ADB…` → стоп (не s4a, откат не определён) | `work\dev\gpu-prep-acpi\deploy-manifest.md:20` |
| 5.7 | Preflight 0.10 не сошёлся: qcpep ≠ E5048729, GFXSUC ≠ E4, elishgpu StageB≠1/Guard≠0 → стоп | `docs\CHECKPOINT.md:357,394` |
| 5.8 | PnP Code 43 / `CM_PROB_FAILED_POST_START` — зафиксировать (не стоп-критерий A1) | `docs\CHECKPOINT.md:359` |

---

## 6. Откат

1. **Служба:** `Set-ItemProperty -Path "HKLM:\SYSTEM\CurrentControlSet\Services\QCDX" -Name "Start" -Value 4 -Type DWord` — `work\dev\gpu-prep-acpi\deploy-manifest.md:164`; `docs\GPU-BRINGUP-V2.md:361,366`.
2. **Драйвер:** вернуть оригинал из бэкапа §2.4 в DriverStore, проверить sha1 = `460A6ADB796E9CB3CC41595AF2AA985FE90E14F0`, `Write-VolumeCache -DriveLetter C` — `deploy-manifest.md:175`; образец `qcpep-install.ps1:21-26`.
3. Удалить/оставить `qcdxkm8250.sys.pre-p1b-<ts>` после успешной проверки.
4. «Закончить отладку» = перезагрузить планшет в обычный режим (`docs\COMMANDS.md:78`).
5. Офлайн-вариант (если планшет не стартует): правка реестра/файла из OrangeFox, бэкап SYSTEM — `docs\CHECKPOINT.md:424`.

---

## Источники

- `docs\COMMANDS.md` §2 (kd), §3b (отладочная загрузка), §4 (:108 замена `.sys`), §7 (запреты).
- `docs\PLAN-2026-11-08.md` §2 Этап A, A1–A5 (стр. 85-94).
- `docs\CHECKPOINT.md`: 357-362 (baseline/Start=3), 394-397 (elishgpu/Start=3), 404-407 (bu до загрузки, loop2 таймаут), 410-419 (дампы CP_PROTECT/ROQ), 425 (P1b подписан).
- `work\scout\gpu-triage-20261108.md` §1 (факты/гипотезы), §4 (следующий шаг, различение CP_PROTECT vs формат).
- `work\scout\drivers-health-20261108.md`, `work\scout\device-problems-20261108.txt` (живой дамп устройства 2026-11-08: IP, путь DriverStore, Start=4, Code 32).
- `work\dev\gpu-prep-acpi\deploy-manifest.md`: 20 (sha1 s4a), 135-165 (Boot 4: Start=3 + restart), 175 (откат P2/драйвера).
- `work\dev\signed\SIGNED.md:60` (P1b), `work\dev\gpu-qcdx-p1b\PROGRESS.md` (сборка/верификация).
- `work\dev\pack1\qcpep-install.ps1:14-26`, `pack-install.ps1:121-131` (процедура замены).
- `work\mimo\tablet-inventory-20261104.txt:241` (исторический путь DriverStore; актуальный — device-problems-20261108.txt).
- kd-скрипты `gpu5.kd`/`gpu4.kd` — по summary скаута (kd-последовательности).
