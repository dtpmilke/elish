# wifi-u1 — PcieInitDxe: power-cycle WLAN_EN (U1)

Рабочий каталог: `C:\elish-pc\work\dev\wifi-u1`.
Основа: **копия A** `C:\elish-pc\data\share\PcieInitDxe.c` (307 строк, sha1 `B83B2FF32EE83E380ED0206941261749601F7D1D`).
Именно она, по дизассемблеру, лежит в образе `Mu-elish-v8g-zf0-resi14-mem0-ur20.img` (`3c130a93…`):
`work\map\wifi-uefi.report.md:5-28`; извлечённый PE — `work\wifi\PcieInitDxe-from-3c130a93.efi`
(sha1 `BC764D5D4C51DA33082EB10A13DA2444E58A86F1`).

**Статус:** исходник, `.inf`, unified diff и отчёт готовы. **UEFI не собирался** (по заданию: «не собирай UEFI,
я соберу сам»). На планшете ничего не запускалось; `ssh/scp/adb/fastboot/kd`, `C:\kd\in.txt`, `secrets\`,
`osslsigncode`, установка пакетов и веб не использовались. Все записи — только внутри
`C:\elish-pc\work\dev\wifi-u1`; оригиналы не изменялись.

---

## 0. Краткий итог

- **СДЕЛАНО.** В `BringUp` перед включением `WLAN_EN` добавлен power-cycle WLAN-домена:
  `PERST#` уже low → `Ms(10)` → `GpioOut(20, low)` → `Ms(300)` → `GpioOut(20, high)`.
  Это повторяет шаг, который делает `elishpcie` Mode `0x1000`
  (`data\share\src\elishpcie\elishpcie.c:785-787`) и которого не было в UEFI.
- **НЕ ТРОНУТО.** `GpioOut(21, BT_EN)` остался после `WLAN_EN high`; `PERST#` (GPIO79) остаётся low
  до шага 229 (бывш. 213) и снимается только после настройки GCC/PHY/RC/ATU. Последовательность
  PCIe/PHY/LTSSM/SMMU/MCFG не менялась. `0x3C3` (U3) **не добавлялся** — U1 остаётся на `0x201`.
- **ДИАГНОСТИКА.** После `high` и `Ms(100)` добавлено только чтение `CFG/IO` GPIO20 в
  `ElishPcie Res[4]/Res[5]` и строка лога `gpio20 cfg … io …`. Ожидается `cfg=0x00000201`,
  `io=0x00000002`; это доказывает, что low/high действительно легли в TLMM, и что U3 не подмешан.
- **СБОРКА/ТЕСТ.** Не выполнялись. Рецепт — §5, критерий — §6.

Оценки уверенности (10-балльная шкала):

| Утверждение | Оценка |
|---|---|
| База — копия A, sha1 `B83B2FF3…`, 307 строк | **10/10** |
| Правка не меняет PCIe/PHY/LTSSM/SMMU и порядок PERST# | **9/10** (по diff; новый PE не дизассемблирован) |
| При `high` обратное чтение даст `CFG=0x201`, `IO=0x2` | **9/10** |
| Low-фаза 300 мс — тот же тайминг, что в рабочем `elishpcie` Mode `0x1000` | **10/10** |
| U1 сам по себе убирает ~50 % отказов SBL/BHI `0xef128100` | **5/10** (гипотеза H1; проверяется 10 загрузками) |
| Сборка по рецепту §5 даст нужный `.efi`/`.img` | **7/10** (дерево WSL не проверялось исполнением) |

---

## 1. База и инварианты

### 1.1. База

| Что | Значение | Источник |
|---|---|---|
| Исходник | `data\share\PcieInitDxe.c`, 307 строк | `Get-Content`/`Get-FileHash` |
| sha1 | `B83B2FF32EE83E380ED0206941261749601F7D1D` | `Get-FileHash -Algorithm SHA1` |
| Версия | A (с `GpioOut(21,…)` на L158) | `work\map\wifi-uefi.report.md:5` |
| Образ | `Mu-elish-v8g-zf0-resi14-mem0-ur20.img` = `3c130a93…` | `docs\SYSTEM-MAP-2026-11-05.md:26` |
| PE из образа | `work\wifi\PcieInitDxe-from-3c130a93.efi`, sha1 `BC764D5D…` | `Get-FileHash` |

Копия B (`data\share\src\PcieInitDxe\PcieInitDxe.c`, 306 строк) отличается только отсутствием
`GpioOut(21,TRUE)`; она базой U1 не является. Если в WSL-дереве лежит B, копирование нашего файла
добавит `GpioOut(21,TRUE)` — это соответствует текущему образу (там A), но формально будет diff
относительно B.

### 1.2. Что не менялось

- `BringUp` после GPIO-блока: GCC/GDSC/RCG/BCR, PARF, PHY-таблица, ECAM, class-code, ATU,
  `DBI+4 |= 6`, `PERST# high`, LTSSM, poll `DBI+0x72c`, чтение `CFG1` — без изменений.
- `SmmuBypassPcie` и `SCTLR` CB73 — без изменений.
- MCFG и `ElishPcie` (кроме добавления `Res[4]/Res[5]`) — без изменений.
- `PcieInitDxe.inf` — скопирован без изменений (35 строк, sha1 `A7D2D0FA…`), `FILE_GUID`,
  `ENTRY_POINT`, `[Sources]` и `[Depex]` те же.
- `0x3C3` в файле отсутствует: проверено поиском `3C3` — совпадений нет. Это важно: U1 не должен
  смешиваться с U3 (GPIO20 pull-up/16 мА), иначе потеряется атрибуция.

### 1.3. Объём diff

```
 data/share/PcieInitDxe.c => work/dev/wifi-u1/out/PcieInitDxe.c | 31 ++++++++++++++++++----
 1 file changed, 26 insertions(+), 5 deletions(-)
```

Шесть hunks: шапка, статические переменные диагностики, GPIO-блок `BringUp`, `Res[6]`/инициализация,
запись `Res[4]/Res[5]` и строка лога. Ни одного hunk в PCIe/PHY/LTSSM/SMMU.

---

## 2. Что именно изменено

### 2.1. `BringUp`: low → 300 мс → high

Было (`data\share\PcieInitDxe.c:154-159`):

```c
  GpioOut(79, 0, 1, FALSE);           /* PERST# в сбросе */
  GpioIn(80, 1, 3);                   /* CLKREQ: pci_e0, pull-up */
  GpioIn(81, 0, 3);                   /* WAKE: вход, pull-up */
  GpioOut(20, 0, 1, TRUE);            /* WLAN_EN */
  GpioOut(21, 0, 1, TRUE);            /* BT_EN */
  Ms(100);
```

Стало (`out\PcieInitDxe.c:161-175`):

```c
  GpioOut(79, 0, 1, FALSE);           /* PERST# в сбросе */
  GpioIn(80, 1, 3);                   /* CLKREQ: pci_e0, pull-up */
  GpioIn(81, 0, 3);                   /* WAKE: вход, pull-up */
  /* U1: power-cycle WLAN-домена до любых обращений к чипу по PCIe.
   * Тайминги как в elishpcie Mode 0x1000 (data\share\src\elishpcie\elishpcie.c:785-787):
   * PERST# уже low → 10 мс → WLAN_EN low 300 мс → high. PERST# остаётся low до снятия в конце BringUp. */
  Ms(10);
  GpioOut(20, 0, 1, FALSE);           /* WLAN_EN low: CFG 0x201, IO 0 */
  Ms(300);
  GpioOut(20, 0, 1, TRUE);            /* WLAN_EN high — как раньше */
  GpioOut(21, 0, 1, TRUE);            /* BT_EN (QCA6390) */
  Ms(100);
  /* только чтение после high: что реально лежит в TLMM (ожидается 0x201 / 0x2) */
  mGpio20Cfg = R(TLMMN + 20 * 0x1000);
  mGpio20Io  = R(TLMMN + 20 * 0x1000 + 4);
```

`GpioOut(20,0,1,FALSE)` даёт ровно `CFG=0x201` (pull-down 1, func 0, drive 0, OE=1) и `IO=0`;
`GpioOut(20,0,1,TRUE)` — `IO=2` при том же `CFG=0x201`. Формула и значения — `PcieInitDxe.c:57-63`,
разбор — `work\map\wifi-uefi.report.md:34-37`.

### 2.2. Диагностика `ElishPcie`

Добавлены статические `mGpio20Cfg/mGpio20Io` (инициализация `0xFFFFFFFF`) и в `OnReadyToBoot`:

```c
  UINT32 Res[6];
  ...
  Res[4] = 0xFFFFFFFF;
  Res[5] = 0xFFFFFFFF;
  ...
  Res[0] = BringUp(&Res[1]);
  Res[4] = mGpio20Cfg;
  Res[5] = mGpio20Io;
  ...
  CHAR16 Msg[192];
  UnicodeSPrint(Msg, sizeof(Msg),
    L"elish PCIe0: step %u id %08x lnksta %08x mcfg %r gpio20 cfg %08x io %08x\r\n",
    Res[0], Res[1], Res[2], St, Res[4], Res[5]);
```

`ElishPcie` теперь 24 байта; первые 16 байт (`step/id/lnksta/mcfg`) не изменились. В исходниках
проекта потребителей `ElishPcie` не найдено (grep по `*.c`, `*.ps1`; в `wifi-gpio20\REPORT.md:270-273`
— также по `*.md`, `*.txt`), но внешний инструмент, читающий ровно 16 байт, теоретически может
получить `EFI_BUFFER_TOO_SMALL`. Риск низкий (см. §7).

### 2.3. Ключевые hunks (полный diff — `u1.diff`)

`u1.diff` (85 строк) — unified diff относительно `data\share\PcieInitDxe.c`:

```bash
git diff --no-index --no-color -- data/share/PcieInitDxe.c work/dev/wifi-u1/out/PcieInitDxe.c
```

Функциональные hunks:

```diff
@@ -154,9 +161,18 @@ BringUp(UINT32 *Id)
   GpioOut(79, 0, 1, FALSE);           /* PERST# в сбросе */
   GpioIn(80, 1, 3);                   /* CLKREQ: pci_e0, pull-up */
   GpioIn(81, 0, 3);                   /* WAKE: вход, pull-up */
-  GpioOut(20, 0, 1, TRUE);            /* WLAN_EN */
+  /* U1: power-cycle WLAN-домена до любых обращений к чипу по PCIe.
+   * Тайминги как в elishpcie Mode 0x1000 (data\share\src\elishpcie\elishpcie.c:785-787):
+   * PERST# уже low → 10 мс → WLAN_EN low 300 мс → high. PERST# остаётся low до снятия в конце BringUp. */
+  Ms(10);
+  GpioOut(20, 0, 1, FALSE);           /* WLAN_EN low: CFG 0x201, IO 0 */
+  Ms(300);
+  GpioOut(20, 0, 1, TRUE);            /* WLAN_EN high — как раньше */
   GpioOut(21, 0, 1, TRUE);            /* BT_EN (QCA6390, DT bt_qca6390 qca,bt-reset-gpio) */
   Ms(100);
+  /* только чтение после high: что реально лежит в TLMM (ожидается 0x201 / 0x2) */
+  mGpio20Cfg = R(TLMMN + 20 * 0x1000);
+  mGpio20Io  = R(TLMMN + 20 * 0x1000 + 4);
 
   C(GCC + 0x6b004, 1);                /* GDSC PCIE_0 */
@@ -243,13 +259,15 @@ OnReadyToBoot(IN EFI_EVENT Event, IN VOID *Context)
-  UINT32                   Res[4];
+  UINT32                   Res[6];
   ...
   Res[1] = 0;
+  Res[4] = 0xFFFFFFFF;
+  Res[5] = 0xFFFFFFFF;
   ...
   Res[0] = BringUp(&Res[1]);
+  Res[4] = mGpio20Cfg;             /* обратное чтение CFG GPIO20 (ожидается 0x201) */
+  Res[5] = mGpio20Io;              /* обратное чтение IO GPIO20 (ожидается 0x2) */
@@ -288,8 +308,9 @@ OnReadyToBoot(IN EFI_EVENT Event, IN VOID *Context)
-    CHAR16 Msg[160];
-    UnicodeSPrint(Msg, sizeof(Msg), L"elish PCIe0: step %u id %08x lnksta %08x mcfg %r\r\n", Res[0], Res[1], Res[2], St);
+    CHAR16 Msg[192];
+    UnicodeSPrint(Msg, sizeof(Msg), L"elish PCIe0: step %u id %08x lnksta %08x mcfg %r gpio20 cfg %08x io %08x\r\n",
+                  Res[0], Res[1], Res[2], St, Res[4], Res[5]);
```

---

## 3. Почему именно такой порядок и тайминги

### 3.1. Что делает рабочий retry

`elishpcie.c:785-787` (Mode `0x1000`, «перезапуск чипа без перезагрузки»):

```c
GpioOut(79, 0, 1, FALSE); SleepMs(10);   /* PERST# low */
GpioOut(20, 0, 1, FALSE); SleepMs(300);  /* WLAN_EN low 300 ms */
GpioOut(20, 0, 1, TRUE);  SleepMs(150);  /* WLAN_EN high 150 ms */
Ls = LinkUp();
```

Тот же цикл в Mode `0x100` (`elishpcie.c:884-890`), но там после high сразу идёт `GpioOut(79,TRUE)`.
По разбору (`work\deepseek\20261106-154238-wifi-wlaon-check.answer.md:89-113`) именно этот
low-импульс 300 мс считается лечащим BHI `0xef128100` в ~50 % случаев; это гипотеза H1, а не
измеренный в этой сессии факт.

### 3.2. Почему в UEFI не 150 мс

В `PcieInitDxe` после `WLAN_EN high` до `PERST# high` проходит заметно больше 150 мс: настройка GCC,
ожидание GDSC/RCG/BCR, PHY-таблица, ECAM, ATU, `Ms(100)` перед снятием PERST
(`out\PcieInitDxe.c:177-229`). Поэтому существующая пауза `Ms(100)` после `high` сохранена: чип
всё равно получает >150 мс до первого PCIe-обращения. Менять её на 150 значило бы менять поведение
без необходимости; U1 этого не делает.

### 3.3. Порядок фаз

| Фаза | Код | Состояние |
|---|---|---|
| 1 | `GpioOut(79,FALSE)` | `PERST#` low |
| 2 | `GpioIn(80/81)` | CLKREQ/WAKE как входы; к чипу по PCIe не обращаемся |
| 3 | `Ms(10)` | пауза, как в `elishpcie` |
| 4 | `GpioOut(20,FALSE)` + `Ms(300)` | WLAN-домен обесточен; `PERST#` всё ещё low |
| 5 | `GpioOut(20,TRUE)` | WLAN_EN high; `PERST#` всё ещё low |
| 6 | `GpioOut(21,TRUE)` | BT_EN high — как в исходной A |
| 7 | `Ms(100)` + чтение GPIO20 | пауза; диагностика |
| 8 | GCC → … → `GpioOut(79,TRUE)` → LTSSM → `CFG1` | low-фаза завершена; первое обращение к чипу — `CFG1` после link-up |

`PERST#` удерживается low с фазы 1 до фазы 8, то есть low-фаза WLAN_EN не пересекается ни с
отпусканием PERST#, ни с LTSSM. Это и есть требование «PERST# удерживается до готовности» и
«low-фаза до любых обращений по PCIe».

### 3.4. BT_EN

В коде A `BT_EN` поднимается **после** `WLAN_EN high`, поэтому в самой последовательности U1
low-фаза происходит до того, как драйвер поднимет BT_EN. Но если BT_EN остался high от загрузчика/
Android, U1 его не опускает: это отдельная гипотеза H1b и отдельная правка U1b (см. §7).
Смешивать её с U1 нельзя — иначе при 7–9/10 не будет ясно, что помогло.

### 3.5. Соответствие плану U1

План из разбора (`…wifi-wlaon-check.answer.md:130-140`) буквально:

```c
Ms(10);
GpioOut(20, 0, 1, FALSE);
Ms(300);
GpioOut(20, 0, 1, TRUE);
Ms(100);   /* существующая пауза */
```

Наш код отличается только тем, что `GpioOut(21,TRUE)` стоит между `high` и `Ms(100)` — как в
исходной копии A. Это сохраняет порядок A и не добавляет BT_EN в low-фазу.

---

## 4. Диагностика: что и где смотреть

Добавлено только чтение, без записи:

- `mGpio20Cfg = R(TLMMN + 20*0x1000)` — `CFG` GPIO20;
- `mGpio20Io  = R(TLMMN + 20*0x1000 + 4)` — `IN_OUT` GPIO20;
- `Res[4] = mGpio20Cfg`, `Res[5] = mGpio20Io`;
- строка UEFI: `elish PCIe0: step … gpio20 cfg 00000201 io 00000002`.

Ожидаемо для U1: **`cfg = 0x00000201`, `io = 0x00000002`**.
Если увидите `0x000003C3` — в образ попала U3, а не U1; если `cfg=0x201`, `io=0` — проблема с
`IO`/OE; если `cfg=0xFFFFFFFF` — `BringUp` не дошёл до GPIO-блока (например, упал `MapMmio`).

Как прочитать:

1. **Экран UEFI** — строка `elish PCIe0: … gpio20 cfg … io …`.
2. **Переменная `ElishPcie`** из Windows (нужны администратор/SYSTEM и
   `SeSystemEnvironmentPrivilege`), GUID `{3f7b2c1e-9a4d-4e6b-8c55-e1150a7f0c01}`, буфер ≥24 байт;
   байты 16–23 — `CFG` и `IO` little-endian.
3. **`C:\Windows\elishpcie.log`** — `elishpcie` при старте печатает `gpio20 <cfg>/<io>`
   (`elishpcie.c:216-219`), но это уже после Windows; для проверки UEFI важнее экран/переменная.

---

## 5. Как собрать (рецепт; не выполнялся)

### 5.1. Предусловия

- WSL Ubuntu-24.04, дерево `~/Mu-Silicium` собрано по `docs\SETUP-PLAN.md:61-69`
  (коммит `4bd8ae83…`, оверлей `mu-elish-overlay.tgz`, `Mu_Basecore.diff`, venv `~/venv`).
- В дереве есть `PcieInitDxe` (обычно `Platforms/Xiaomi/elishPkg/Drivers/PcieInitDxe/`,
  в распакованном срезе — `dxe/PcieInitDxe/`).
- `iasl`, `dtc`, clang/lld и `CLANGPDB_AARCH64_PREFIX` — по `docs\CHECKPOINT.md:15-16`.
- `phytbl.h` уже лежит рядом с `PcieInitDxe.c` в дереве; в `out\` его нет намеренно — вы просили
  только `.c` и `.inf`. Если в дереве его нет, скопируйте `data\share\src\PcieInitDxe\phytbl.h`
  (sha1 `81EBB752…`). **Не берите** `data\share\src\elishpcie\phytbl.h` (sha1 `235F5C53…`): размер
  тот же (5940 Б), но это другая таблица — для драйвера elishpcie, не для UEFI.

### 5.2. Команды

```bash
# WSL, из ~/Mu-Silicium
source ~/venv/bin/activate
export CLANGPDB_AARCH64_PREFIX=aarch64-linux-gnu-
cd ~/Mu-Silicium

# найти каталог драйвера в этом дереве
D=Platforms/Xiaomi/elishPkg/Drivers/PcieInitDxe
[ -f "$D/PcieInitDxe.c" ] || D=dxe/PcieInitDxe
test -f "$D/PcieInitDxe.c" || { echo "PcieInitDxe не найден"; exit 1; }

# файлы U1 (только эти два; phytbl.h в дереве уже есть)
cp /mnt/c/elish-pc/work/dev/wifi-u1/out/PcieInitDxe.c   "$D/PcieInitDxe.c"
cp /mnt/c/elish-pc/work/dev/wifi-u1/out/PcieInitDxe.inf "$D/PcieInitDxe.inf"

python3 build_uefi.py -d elish
```

Если вы собираете образом через `build_pepoff.sh`, он **не копирует** драйвер: сначала выполните
`cp` выше, затем:

```bash
bash /mnt/c/elish-pc/data/xe/elish-gpu/next/build_pepoff.sh wifi-u1 \
  <тот же DSDT.aml, что у базового образа> \
  <тот же SSDT_ELSHGPU.aml, что у базового образа>
```

(`build_pepoff.sh` собирает `~/Mu-Silicium/Mu-elish.img` и копирует его в
`data/xe/elish-gpu/next/img/Mu-elish-wifi-u1.img`; см. `build_pepoff.sh:1-27`.)

### 5.3. Проверка сборки

```bash
EFI=$(find ~/Mu-Silicium/Build -name PcieInitDxe.efi | head -1)
echo "$EFI"
strings -el "$EFI" | grep -F 'gpio20 cfg'      # новая строка должна быть
```

Дополнительно можно посмотреть, что рядом с `GpioOut(20)` появились два вызова и `Stall`:

```bash
llvm-objdump -d "$EFI" | grep -i -E '493e0|2710'   # 300000 и 10000 мкс
```

Точные имена/инлайнинг зависят от оптимизации, поэтому главный признак — строка `gpio20 cfg` в PE
и последующее чтение `ElishPcie`/экран. Байтовый sha1 нового образа сравнивать бессмысленно:
сборка недетерминирована (`docs\SETUP-LOG.md:33`).

---

## 6. Критерий приёмки и план проверки

### 6.1. Критерий

**10 последовательных загрузок, в каждой qcwlan стартовал с первой попытки:**

- в `C:\Windows\elish-wifi.log` для этой загрузки **нет** строки `try N:`;
- есть `start: OK` и `wifi up`;
- нет события qcwlan **5006**;
- в `C:\Windows\elishpcie.log` нет `mode 1000` за это время;
- на экране UEFI/в `ElishPcie`: `gpio20 cfg 00000201 io 00000002`.

Любой `try`, 5006 или `mode 1000` — сброс серии. При базовой частоте ~50 % 10/10 дают p≈0,001.

### 6.2. Команды после каждой загрузки

```powershell
Select-String -Path C:\Windows\elish-wifi.log -Pattern 'try \d+:'
Select-String -Path C:\Windows\elish-wifi.log -Pattern 'start: OK|wifi up'
Get-WinEvent -FilterHashtable @{LogName='System'; Id=5006} -MaxEvents 20
Select-String -Path C:\Windows\elishpcie.log -Pattern 'mode 1000'
```

Лог `elish-wifi.log` дописывается: перед серией зафиксируйте время/смещение или сохраните копию,
иначе старые `try` смешаются с новыми.

### 6.3. Что делать по результату

- **10/10** — U1 принят; retry остаётся страховкой. Следующий шаг — не U1b, а решение, нужно ли
  ещё что-то (U2/WLAON или U3/GPIO20), отдельной серией.
- **7–9/10** — U1 помог, но не полностью. Отдельной правкой U1b добавить `BT_EN low` в тот же
  power-cycle (гипотеза H1b, `…wifi-wlaon-check.answer.md:142`); не смешивать с U2/U3.
- **0–6/10** — U1 не является решением. Не добавлять U1b «на всякий случай»; переходить к U2
  (WLAON, `work\dev\wifi-wlaon`) или U3 (`work\dev\wifi-gpio20`), по одной правке.
- **Первая загрузка** — по правилам проекта под kd (`docs\RUNBOOK.md:10-26`), это делает
  координатор, не этот агент.

---

## 7. Риски

1. **WLAN_EN low при уже включённом BT_EN.** Если BT_EN остался high от загрузчика/Android, U1 его
   не опускает: WLAN-домен обесточивается, BT-домен нет. Если у модуля общий рельс/sequencer, полного
   power-cycle может не быть. Это H1b; лечится отдельной U1b (`GpioOut(21,FALSE)` до low-фазы).
   В самом коде A BT_EN поднимается только после `WLAN_EN high`, поэтому в рамках U1 порядок не
   нарушен.
2. **Задержка загрузки +310 мс.** `Ms(10)` + `Ms(300)`; `Ms(100)` была и осталась. Для загрузки
   UEFI это незаметно, но в серии из 10 загрузок добавляет ~3 с суммарно.
3. **Ошибочный порядок.** Если low-фазу случайно поставить после `PERST# high` или после LTSSM,
   это будет обращение к работающей PCIe-ссылке и может дать link down/повторную инициализацию.
   В U1 low-фаза стоит до GCC/PHY/RC/LTSSM, `PERST#` всё это время low — это проверено по diff.
4. **`ElishPcie` 16→24 байта.** Потребителей в исходниках не найдено, но внешний инструмент с
   буфером ровно 16 байт может получить `EFI_BUFFER_TOO_SMALL`. Проверить перед следующим шагом.
5. **Рельсы S4/S5/S6/S8a не управляются.** Если WLAN-домен питается не только через WLAN_EN,
   low-импульс может не снять питание полностью (H4 из разбора). Тогда U1 не даст 10/10, и это
   будет аргументом за PMIC-шаг, а не за повторение U1.
6. **300 мс может быть мало для конкретной ёмкости рельса.** В `elishpcie` Mode `0x1000` этого
   хватает (проверено на железе, `docs\memory\project-elish-mu-silicium.md:53`), поэтому U1
   повторяет 300 мс, а не выдумывает новое значение.
7. **Сборка не проверена.** В этой сессии нет компиляции/линковки; возможны только ошибки
   компиляции (маловероятны: добавлены простые `Ms`/`GpioOut`/чтения и массив). Новый PE не
   дизассемблирован, поэтому «0x201/0x2» — ожидание, а не измерение.
8. **Не та копия в дереве.** Если WSL-дерево содержит B, наш файл добавит `GpioOut(21,TRUE)`.
   Для текущего образа (A) это правильно; но перед сборкой стоит сверить, что базой выбрана A
   (307 строк, GPIO21 на L158), иначе diff относительно B будет шире.
9. **Не тот `phytbl.h`.** В комплекте две разные таблицы с одинаковым размером: UEFI
   (`data\share\src\PcieInitDxe\phytbl.h`, sha1 `81EBB752…`) и `elishpcie`
   (`data\share\src\elishpcie\phytbl.h`, sha1 `235F5C53…`). В дереве должна остаться UEFI-таблица;
   подмена даст неверные PHY-настройки и, скорее всего, link down.

---

## 8. Что не делалось / оговорки

- **UEFI не собирался** — по заданию. Рецепт §5 не исполнялся; `PcieInitDxe.efi`/`.img` в `out\`
  нет.
- **На планшет не ходил**: `ssh/scp/adb/fastboot/kd`, `C:\kd\in.txt`, `secrets\`, `osslsigncode`,
  установка пакетов, веб — не использовались.
- **Оригиналы не изменялись**: запись только в `work\dev\wifi-u1`; `data\share\PcieInitDxe.c`
  остался с sha1 `B83B2FF3…`.
- **Статическая проверка исходника**: 328 строк, баланс `{}` 30/30, `()` 273/273, `0x3C3`
  отсутствует, `git diff --check` без замечаний, diff — 26 вставок / 5 удалений.
  `git -c core.autocrlf=false apply u1.diff` на чистую копию A даёт **байт-в-байт**
  `out\PcieInitDxe.c` (sha1 `186AE8CA…`) — diff полный и применяется без конфликтов.
- **Причинность U1** остаётся гипотезой H1: разбор `…wifi-wlaon-check.answer.md` сильный, но
  10 загрузок не выполнялись. Если U1 не даст 10/10, это не обязательно ошибка реализации —
  возможно, дело в BT_EN (H1b), рельсах (H4) или WLAON (H2).

---

## 9. Доказательства: ФАКТ / ГИПОТЕЗА

| Тип | Утверждение | Доказательство |
|---|---|---|
| **ФАКТ** | База — копия A, 307 строк, sha1 `B83B2FF3…` | `Get-FileHash`; `work\map\wifi-uefi.report.md:5` |
| **ФАКТ** | В образе `3c130a93` — A (есть `GpioOut(21,TRUE)`) | `work\map\wifi-uefi.report.md:7-28` |
| **ФАКТ** | Исходный `BringUp` только поднимает GPIO20, low нет | `data\share\PcieInitDxe.c:157` |
| **ФАКТ** | `elishpcie` Mode `0x1000`: PERST low 10 мс → WLAN low 300 мс → high 150 мс | `data\share\src\elishpcie\elishpcie.c:785-787` |
| **ФАКТ** | `GpioOut(20,FALSE)` = `CFG 0x201, IO 0`; `TRUE` = `CFG 0x201, IO 2` | `data\share\PcieInitDxe.c:57-63`; `work\map\wifi-uefi.report.md:34-37` |
| **ФАКТ** | U1 добавлен до GCC/PHY/RC/LTSSM, PERST# low до шага 229 | `out\PcieInitDxe.c:161-175`, `:229` |
| **ФАКТ** | `0x3C3` в U1 отсутствует; U3 не подмешан | поиск `3C3` по `out\PcieInitDxe.c` — 0 совпадений |
| **ФАКТ** | `u1.diff` применяется к копии A и даёт `out\PcieInitDxe.c` байт-в-байт | `git -c core.autocrlf=false apply u1.diff` → sha1 `186AE8CA…` |
| **ФАКТ** | `.inf` не изменён | `out\PcieInitDxe.inf` sha1 `A7D2D0FA…`, 35 строк |
| **ФАКТ** | UEFI не собран, планшет не трогали | эта сессия: только файловые операции в `wifi-u1` |
| **ГИПОТЕЗА** | Отсутствие power-cycle WLAN_EN — причина ~50 % BHI `0xef128100` | H1 из `…wifi-wlaon-check.answer.md:89-126`; retry `Mode 0x1000` лечит |
| **ГИПОТЕЗА** | 300 мс достаточно на elish | `elishpcie` работает с этим таймингом; отдельно не измерялось |
| **ГИПОТЕЗА** | BT_EN high не держит WLAN-рельс | не проверено; если держит — U1b |
| **ГИПОТЕЗА** | `ElishPcie` 16→24 байта не ломает потребителей | в исходниках потребителей нет; внешние не проверены |

---

## 10. Файлы и хэши

| Файл | Строк | sha1 | Назначение |
|---|---:|---|---|
| `out\PcieInitDxe.c` | 328 | `186AE8CA3AD348260EDBE782DC597744ADA6EFD4` | U1-исходник (копия A + low/high + диагностика) |
| `out\PcieInitDxe.inf` | 35 | `A7D2D0FA0D2F0789967CB5D182D0A99B0137B873` | без изменений (из `wifi-gpio20`) |
| `u1.diff` | 85 | `3B9EC7A3E953F18FD974C0A0210100832112CEFC` | unified diff от `data\share\PcieInitDxe.c` |
| `REPORT.md` | — | — | этот отчёт |

Исходная база для сверки: `data\share\PcieInitDxe.c`, 307 строк,
sha1 `B83B2FF32EE83E380ED0206941261749601F7D1D`.

`out\PcieInitDxe.c` — это запрошенный в задании `PcieInitDxe.c.u1`; имя файла в `out\` дано по
финальному списку выходов.

---

## 11. Итог для координатора

1. Взять `out\PcieInitDxe.c` и `out\PcieInitDxe.inf`, положить в дерево `~/Mu-Silicium`
   (`$D`, см. §5.2).
2. Собрать `python3 build_uefi.py -d elish` (или `build_pepoff.sh` после `cp`).
3. Проверить в PE строку `gpio20 cfg` (§5.3).
4. Загрузить **только `fastboot boot`** (не `flash`), первая загрузка — под kd.
5. 10 чистых загрузок; критерий — §6.1. Ожидаемая строка UEFI: `gpio20 cfg 00000201 io 00000002`.
6. При 7–9/10 — отдельная U1b (BT_EN low), не смешивать. При 0–6/10 — U2/U3 отдельно.
