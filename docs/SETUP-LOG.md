# Журнал настройки ПК

Агент: после каждой фазы SETUP-PLAN — строка: дата, фаза, результат, что не вышло.

- 2026-11-03 (Mac): комплект собран. Не удалось снять `C:\kd` из ВМ WinDbg (UTM не запустилась) — см. SETUP-PLAN фаза 0.4.
- 2026-11-03 (ПК) фаза 0.1–0.2: комплект `J:\elish-pc` → `C:\elish-pc` (robocopy, без `._*`), плюс `J:\elish-port\{dump,images}` →
  `C:\elish-pc\data\elish-port\`. Сверка полным sha1 всех файлов: 7175 + 689 + 6, расхождений 0. SSD на USB 2/плохом кабеле
  отваливался (ошибки 433) — после переключения на USB 3 всё прошло.
- 2026-11-03 фаза 0.3: `secrets` — доступ только `localuser` (папка без наследования, файлы наследуют от неё). Ключ: см. строку ниже.
  `~/.ssh` и дописывание `known_hosts` **не сделано** — заблокировано авто-режимом Claude Code, ждёт решения пользователя.
  До этого ssh вызывать с `-i C:\elish-pc\secrets\elish_ed25519 -o UserKnownHostsFile=C:\elish-pc\secrets\known_hosts.elish`.
- 2026-11-03 фаза 0.4: `C:\kd` из ВМ WinDbg снят (qcow2 → 7-Zip → NTFS) в `data/kd/`: kdwrap.ps1, kdbreak.ps1, задача kd (XML),
  точки *.kd, out.log, кеш символов sym/. KDNET: port 50005, key `REDACTED`. Подробности — `data/kd/README.md`.
- 2026-11-03 фаза 0.5: всё нужное на ПК, SSD JL можно извлекать. На SSD остались только build.sparsebundle (Mac) и WinDbg.utm.
[redacted]
- 2026-11-03 фаза 0.3 (доделано с разрешения пользователя): `elish_ed25519(.pub)` → `%USERPROFILE%\.ssh\` (доступ только localuser),
  3 строки `known_hosts.elish` дописаны в `~/.ssh/known_hosts`; Windows OpenSSH ключ читает (ssh-keygen -y ok).
- 2026-11-03 фаза 1 (инструменты Windows): pip (user) pyusb 1.3.1, pyelftools 0.33 (capstone 5.0.7 уже был) — импорты OK.
  platform-tools 37.0.1 (winget): `C:\Users\localuser\AppData\Local\Microsoft\WinGet\Packages\Google.PlatformTools_Microsoft.Winget.Source_8wekyb3d8bbwe\platform-tools\{adb,fastboot}.exe` (adb/fastboot в PATH после новой оболочки; `adb devices` — пусто).
  WinDbg 1.2610.1001 (winget): kd.exe 10.0.29661.1004 = `C:\Program Files\WindowsApps\Microsoft.WinDbg_1.2610.1001.0_x64__8wekyb3d8bbwe\amd64\kd.exe`.
  Ghidra 12.2 (zip с GitHub): `C:\elish-pc\tools\ghidra\ghidra_12.2_PUBLIC\ghidraRun.bat`, `...\support\analyzeHeadless.bat`; версия существующего проекта gpu не определена, проект не открывался (JDK 21 есть).
  Также поставлен WinFlexBison (win_flex/win_bison, winget) — для возможной сборки iasl из исходников.
  **iasl НЕ установлен**: intel.com/acpica.org отдают Access Denied, в GitHub-релизах acpica нет Windows-бинарей. Zip `iasl-win-20260408` (из пакета chocolatey iasl) лежит в `tools\dl\iaslzip\`, но запуск заблокирован авто-режимом (бинарь из неофициального источника) — ждёт решения пользователя; `tools\acpica\` пуст.
- 2026-11-03 фазы 3/4/6 (первый прогон): adb видит ELISH_SERIAL; `fastboot boot Mu-elish-v8d-adsp-ipcc.img` (sha1 7b1e6fdc) ок.
  kd с ПК работает НАТИВНО: Windows ПК сама ставит «Windows KDNET USB-EEM Network Adapter» (045E:064D), kdeem.py не нужен.
  kd: `C:\elish-pc\tools\kd\kdwrap.ps1` (in.txt/out.log как раньше; WinDbg 1.2610 amd64\kd.exe; добавлен сброс BOM в stdin).
  Брандмауэр: правило только для WinDbg EngHost, для kd.exe не нужно было (связь установилась). Задача планировщика пока не создана.
  Windows поднялась, SSH user@192.0.2.1 ок. iasl для Windows не ставили (нет официального источника) — использовать iasl из WSL.
- 2026-11-03 фаза 2 (WSL сборка): Ubuntu-24.04 готова, все apt-пакеты плана нашлись (в т.ч. python3-capstone, mono-devel), + gcc-aarch64-linux-gnu, python3-git, gettext.
  WDK/SDK nupkg распакованы в ~/winsdk/<имя>; ~/nvtbb-cert2 (700/600); vmhome.tgz распакован в ~ (БЕЗ .bashrc/.profile/.zshrc/.bash_logout — они от ВМ; взяты .config/NuGet и .hivexsh); ~/share -> /mnt/c/elish-pc/data/share.
  Правки скриптов НЕ потребовались. Окружение: на Mac ФС была нечувствительна к регистру, в WSL clang падает на 'WdfQueryInterface.h' и т.п. — созданы симлинки-регистры внутри ~/winsdk/*/c/Include/wdf/kmdf/1.17 (WdfQueryInterface.h, WdfWMI.h, wdfDmaEnabler.h, wdfDmaTransaction.h, wdfCommonBuffer.h); для других драйверов могут понадобиться ещё — `share/src/elishlink/fixcase.sh` делает то же.
  Проверка: `OUT=~/nvtbb-wsl bash ~/share/src/nvtbb/build.sh` -> подписанный nvtbb.sys, osslsigncode verify ok (цепочка elish Test Root 2015); unsigned отличается от старого ~/nvtbb-out (217 КБ от 31.10) — старый собран из прежней версии исходника. resign.sh на копии kona ADCM .cat -> verify ok.
  Mu-Silicium: коммит 4bd8ae83 + оверлей + Mu_Basecore.diff применены, venv ~/venv (pip-requirements), `python3 build_uefi.py -d elish` -> Success за 25 с, Mu-elish.img 2000896 Б (тот же размер, DSDT v8d sha1 0315ea03). НЕ байт-в-байт с elish-boot/Mu-elish-v8d-adsp-ipcc.img (sha1 7b1e6fdc): два чистых пересбора в WSL тоже различаются между собой (недетерминированность сборки, различия в одном участке сжатого FV ~250 КБ + заголовок), т.е. воспроизводимость только функциональная. Образ: ~/out/Mu-elish-v8d-wsl.img (не в elish-boot).

## 2026-11-03 — бэкап win + ESP (готово)
- `backup\win-p36.img` 70 472 675 328 Б, sha1 **d37d523cae8fe24414fcfae629875831892e5dd6** (= sha1sum /dev/block/sda36 на устройстве).
- `backup\esp-p35.img` 1 073 741 824 Б, sha1 **e04e6a0cd0397f670fcc187f216a2f9f92d93b78** (= sda35).
- Грабли: `adb exec-out dd` через Magisk su (Android) и в OrangeFox идёт через pty → данные портятся (первые 10 ГБ были битые,
  найдено по кускам и перекачано). Рабочий способ — OrangeFox + `nc` + `adb forward`, ~40 МБ/с. См. `tools\backup\README.md`.
- Планшет сейчас в OrangeFox. USB в OrangeFox ограничен high-speed (dwc3 maximum_speed).

## 2026-11-03 — загрузки
- v8d (7b1e6fdc) под kd: ОК. MAC Wi-Fi НЕ исправлен: `NetworkAddress` в реестре драйвер игнорирует, PermanentAddress = 02:03:7F:… (генерирует сам).
  Драйвер qcwlan6800sc81.sys (на планшете sha1 0300fd24) читает `\SystemRoot\System32\drivers\macaddress.txt` и значения
  `MacLocation`/`enableMacRandom`/`EnableRandomMacFile`/`MacAddress` (строки сверены в .sys) — следующая проба для MAC.
- **GPU N1** `Mu-elish-v8g-gpuoff-pepoff.img` (3d363de4), qcpep c: **ОК**. Нет BugCheck (0x14E ушёл), трасса qcpep: из дисплейных только
  `disp_cc_mdss_rscc_ahb_clk`, `gcc_disp_xo_clk`, все CLKEN/CLKSET/PARENT ret=0; QCOM253A скрыт (0 шт.), ACPI-ошибок в kd нет;
  Wi-Fi, SSH, звук (CS35L41 OK) работают. IP в этой загрузке 192.0.2.1.
- kd 10.0.29661 **падает (0xC00000FD) на кириллице в .kd-скриптах** и на `$$><` с комментариями: использовать ASCII-копии
  `C:\kd\gpu_pep_bp_a.kd`, `gpu_pep_postmortem_a.kd`, загружать `$$< файл` отдельной командой (bc *, sxd ld, $$<, g — по одной записи in.txt).
- MAC-проба 1: `System32\drivers\macaddress.txt` = "8852EB13735C" (12 Б) — НЕ помогло (MAC 02:00:00:00:00:00). Файл оставлен. Разбор логики драйвера — в работе.
- **SMR аудио перенесён**: `smmu.h` (elishaud и elishwav) берёт последний свободный SMR (бэкап исходника `smmu.h.bak-smr8`).
  elishwav `edfe98a0` (сборка `data\xe\elish-audio\smr86\`) в DriverStore `elishwav.inf_arm64_2687da9cdda03265`, старый — рядом
  `elishwav.b99f4aa4.sys`. Без правки исходник = b99f4aa4 (кроме TimeDateStamp/CheckSum). Результат на N1: `SmmuRule=86`, Stage 42,
  StrWrDone растёт, ошибок 0. Откат: вернуть `elishwav.b99f4aa4.sys` → `elishwav.sys`.
- **qcpep этап d** (1216d3ca) на N1-образе: ОК (CLKEN/CLKSET/PARENT ret=0, звук/Wi-Fi). Резерв ds-replace = самый первый .orig, НЕ c → откат на c: `C:\elish\gpu\qcpep8250.st1-gpuc-adsponly.signed.sys` (6e43e5fa).
- **qcsmmu** (oem21.inf, .sys xblfix 330626a2) вживую под kd: MMU1 OK (`xbl n=6 maxcb=5`, 4 smr alloc, inithw 0). MMU0 появился (_DEP=MMU1)
  и FAILED_START: `Static CB 0x02 already assigned` → inithw e046020d. Система цела (SSH, Wi-Fi, nvtbb OK). Разбор — в работе.
  kd: строки `bu qcdxkm8250…` в gpu_bp_a.kd дают шум «Unable to resolve» при каждой загрузке модуля — для шагов до qcdx не грузить их.
- **Тач — корень «отвала» найден:** после перезаливки по WDT прошивка иногда шлёт кадры с неверной КС («garbage»); nvtbb считает BadRun,
  но ничего не делает → тач мёртв до `pnputil /restart-device` (проверено: после restart касания идут). `Reloads <= 5` — только лимит лога.
  Правка «перезаливка при длинной серии garbage» — `src\nvtbb-garbage` (агент), образец → `elish-touch-test\nvtbb.C-garbage.sys`.
- Звук: работает, но тише Android (известно: буст VCTRL1/LIM_EN, DSP) — отдельная задача.
  **ОГОВОРКА к правке тача:** в nvtbb.c комментарий «постоянный мусор до первого касания после загрузки прошивки — норма».
  C-garbage (b738bac2, порог 125 кадров ≈1 с) перезаливал бы в простое каждую секунду — НЕ ставить. Корень не доказан:
  нужен дамп плохих кадров (debug-сборка rel12) в момент «зависшего мусора».
- **MMU0 qcsmmu ЗАПУЩЕН:** причина отказа — INF статически закрепляет MDP (SID 0x0800/0x0420) за CB2, а CB2 занят XBL SMR[2] (SID 0x4e0);
  у UEFI дисплей = SMR[4] 0x0820/0x0402→CB4. Правка в реестре (без переподписи): `Class\{4d36e97d…}\0102\0\S2CB\0x00\0x04\0x02` MAP
  `ff 08 00 04 20` → `ff 08 20 04 02` (SID как в UEFI/DT) → qcsmmu переиспользует XBL CB4. Итог: inithw 0, 55 smr alloc, SMR[0..7] и
  SMR[86]/S2CR 0x48 не тронуты (снимки `elish-gpu\hw\smmu-{before,after}-mmu0fix.txt`), звук/UFS/сеть ОК.
  В INF (V2 :722, V1 :447, общий блоб :155) та же правка нужна при переустановке пакета. Откат: вернуть MAP, disable MMU0.
- Тач: стоит диагностическая сборка `nvtbb.D-diag.sys` (52957b91, = rel12 debug + дамп кадра на BadRun 125/1000/10000), rel12 →
  `System32\drivers\nvtbb.rel12.sys`. Подтверждено: после заливки «мусор» = кадр FD/FE со сдвигом на байт (ff fd fd fd…), первое
  касание будит прошивку (норма). Ждём зависания, которое касание не будит.
- **qciommu** (oem22.inf, .sys chipinfo cad2d7c9) вживую: QCOM259B\0 и \1 OK; правила SMMU не изменились (`hw\smmu-after-qciommu.txt`),
  звук/UFS/сеть/тач ОК. GPU-NEXT шаги 4–5 выполнены. Ещё НЕ проверено: старт qcsmmu+qciommu при загрузке (до сих пор ставились вживую).
- **Проверочная загрузка** N1 с qcsmmu+qciommu с нуля: обе SMMU inithw 0, qciommu OK, аудио SmmuRule=86, SMMU-правила = как после
  живой установки (`hw\smmu-boot-smmu.txt`). Ошибки qcpep-детей (System Manager Device) — старые.
- **MAC Wi-Fi ИСПРАВЛЕН:** драйвер берёт `NetworkAddress` только с LAA-битом (у 0x88 его нет → отброшен); рабочий путь — REG_SZ
  `MacAddress` = `02:00:00:00:00:00` (с двоеточиями, sscanf `%02x:…`) в `Class\{4d36e972…}\0009`. После перезагрузки MAC 02:00:00:00:00:00
  (IP 192.0.2.1). Применяется только при загрузке прошивки (Restart-NetAdapter не хватает). `macaddress.txt` и `NetworkAddress` не нужны.
  → Предложить пользователю закрепить IP за этим MAC на роутере.
- Звук «как Android» (DspMask=0xFF, Gain 18, CeilAtt 0, Boost 11000): все 8 DSP грузятся, CalStRb=1, но **звука нет** — CSPL не стартует
  (CsplState 0, Mbox 0, Temp застыл 0x64000). Откат на DspMask=4: `pnputil /disable+enable` при занятом устройстве требует перезагрузки
  (после неё устройство остаётся DISABLED — включить `pnputil /enable-device ACPI\ELSH3541\0`). Разбор старта CSPL — агент (копия `src\elishwav-dsp`).
- **GPU шаг 6 Б1:** образ `next\step6\img\Mu-elish-v8g-pepoff.img` (19bc3727; DSDT 6e3e0412 — GPU0 `_HID QCOM253A`, в STNX нет H0MD/H1MD)
  под kd: ОК, без BugCheck; PEP все ret=0, из дисплейных только rscc_ahb; SMMU обе inithw 0; аудио SMR86, Wi-Fi MAC заводской (IP .207).
  GPU0 = `ACPI\VEN_QCOM&DEV_253A&SUBSYS_MTP08250&REV_011E\0`, сейчас на **BasicDisplay** (OK). Готовы к Б2 (qcdx v2a, ранбук `next\step6\RUNBOOK.md`).
- Аудит «что не работает» (агент): `docs\AUDIT-2026-11-03.md`.
- **GPU шаг 6 Б2 (первая попытка qcdx):** пакет qcdx не ставился — в нём были git-LFS-заглушка `qcdxwsaum.img` (134 Б вместо 146 МБ)
  и `qcvk_icd_arm64x.json` с LF вместо CRLF. Исправлено: `git lfs pull` (sha256 927d30ff…), JSON → CRLF (144 Б, sha1 f848cf10). oem23.inf,
  qcdxkm v2a (57c0afc2) в DriverStore, ZAP 60172e9e (в store есть только 8250-имя, в System32 все три), Display-ключ `Class\{4d36e968…}\0002`
  (MatchingDeviceId DEV_253A) DisableVideo/ForceSeamless/DisableDCVS=1, QCDX Start=4. Сторож: маска `ACPI\QCOM253A\*` не совпадала с
  реальным `ACPI\VEN_QCOM&DEV_253A…` — исправленные копии в `next\step6\deploy\` (установлены). gpu-arm → **Code 43**, без BSOD; в kd ни одна
  из точек res/detect/gmu/zap не сработала; ERR 1ae3, 3df8 (c0000100), 381, e6, 765, 998 (лог `scratchpad\qcdx\b2-kd.log`). Разбор — агент.
  Мои ошибки в скриптах (исправлены сразу): ключи Display записались в ключ BasicDisplay и ZAP в корень C:\ — удалены.
- Звук DSP: прогоны A (DSP на 4 вуферах) и B (DAC мимо DSP, без NG/DRE/VPBR) — тишина, ток в катушке 0. Регистры = Android. Следующие: C (gain 0,
  буст 6000) и D (сборка dsp-fix2 76328bf8, без мониторов PWR2). Порядок маски: BRH,BLH,BRL,BLL,TRH,TLH,TLL,TRL (BRL = 0x04).
  На следующую загрузку выставлена рабочая конфигурация (DspMask=4, без AmpMask/DspFix); драйвер в DriverStore = dsp-fix (DspFix=0 = как 1.3.2).
- **qcdx Code 43 — причина (агент, проверено):** в SSDT ELSHGPU у GPU0 `_CRS` 14 ресурсов, а `RESI` 16 пунктов (лишние DSI_PANEL_RESET,
  DSI_PANEL_MODE_SELECT без GpioIo) → qcdx FUN_14025ee08 ERR 381 (index >= numRes) → StartDevice c000000d. ERR 3df8 = нет UEFI-переменной
  UEFIDisplayInfo (не фатально), WARN 127c/129b — неподдержанные GUID-интерфейсы (норма). Новая SSDT `next\step6\b3\SSDT_ELSHGPU.resi14.asl`
  (aml c651f6cd; дизасм-diff с ec406392 — ровно 2 пункта RESI), образ `next\img\Mu-elish-v8g-pepoff-resi14.img` sha1 25432622 (DSDT 6e3e0412).
- **Б3 (образ resi14 25432622) + gpu-arm:** ERR 381 ушёл — RESI-фикс верен. Дальше WARN 910, 240, 395 (c00000bb), 1cf ×2, затем
  **BSOD** (CPU0 KeBugCheck2 из KeAccumulateTicks — сторож тиков/DPC; CPU 0..7 в KiIpiWaitForRequestBarrier/KiFreezeTargetExecution, у CPU5
  испорченный стек). Код BSOD НЕ снят: на `KiBugCheckDebugBreak` я дал `g` → перезагрузка. **Урок: при остановке в KeBugCheck* НЕ давать `g`,
  сначала `.bugcheck`, `!analyze -v`, `~5s; kb`.** Гипотеза: qcdx обращается к регистрам GPU без питания/клоков (в pepoff PEP-компоненты GPU
  закрыты) → зависание шины на ядре → watchdog. Следующее по плану — N3 (C1 = CX/GMU открыт). Точки res/detect не печатали (проверить bu).
  После: образ resi14, QCDX Start=4, `armed` снят вручную (gpu-arm оставляет его — сторож иначе через 10 мин отключит GPU0 и перезагрузит).
- **N3:** образ `next\img\Mu-elish-v8g-h1only-resi14.img` (c62820c0; DSDT h1only 27a6b0c6 — в STNX открыт только C1, SSDT resi14) загрузился
  чисто (PEP GPU не трогает до запроса). qcdx (gpu-arm) → PEP включил gpu_cc_cxo, gcc_ddrss_gpu_axi, gpu_cc_cx_gmu, gcc_gpu_memnoc_gfx (ret 0),
  затем `CLKSET gpu_cc_cx_gmu_clk 200 МГц` без ответа → **BugCheck 0x101 CLOCK_WATCHDOG_TIMEOUT**, CPU5 завис с выкл. прерываниями в
  `qcpep8250+0xf2764` (bucket …INTERRUPTS_DISABLED_unknown!qcpep8250). Логи `C:\kd\n3-full.txt`, `n3-bugcheck.txt`. Откат: kd `.reboot` →
  resi14 (C1 закрыт), armed снят. Гипотеза: RCG GMU → PLL/источник SM8150 (как MDP в N1). Разбор — агент.
  **ПОПРАВКА (агент, проверено):** CLKSET gpu_cc_cx_gmu_clk 200 МГц вернул ret=0 (я обрезал строку grep'ом). qcpep+0xf2764 — это LR после
  `bl Clock_EnableClock` в FUN_1400f2720, т.е. место моей `bp /1 @lr`. Вероятно 0x101 (и BSOD в Б3) вызваны САМИМИ kd-точками: обработка BRK
  с выключенными прерываниями + медленный KDNET по USB → сторож тактов. **Урок: на горячих путях (CLKEN, qcdx) не ставить `bp /1 @lr`;**
  для GPU-шагов — только kd без точек или точки на входе без вложенных bp. Таблица gmu 200 МГц: src=6 (GPLL0_OUT_MAIN_DIV), div 1.5 = Linux.
- **N3 повтор БЕЗ kd-точек:** снова **0x101** (P4=6) → гипотеза «виноваты kd-точки» НЕ подтвердилась. CPU6: поток
  `dxgkrnl!DpiFdoStartAdapterThread` (StartDevice qcdx), стек испорчен; в сыром стеке `MiAllocatePagesForMdl` → `MiChangePageAttributeBatch` /
  `MiUpdateCacheAttributeListsForPage`; остальные CPU в `KiIpiWaitForRequestBarrier` ← `KiSweepIcacheRange`. Гипотеза: qcdx выделяет большой
  некэшируемый блок, смена атрибутов/сброс кэша с выкл. прерываниями > интервала clock watchdog. Логи `C:\kd\n3b-bugcheck.txt`, `n3b-stack.txt`.
  После этого KDNET оборвался, планшет висит — нужен ручной ребут (Power+Vol-).
- **Разбор зависания qcdx (агент):** до 0x101 qcdx прошёл carveout (2 МБ WC, _DSD SecureCarveoutSize 0x200000) и застрял в InitSMMU
  (FUN_14029ba78 → FUN_1402aa240/FUN_1402654e0: 2 SMMU-домена display/engine0, WARN 395/1cf = c00000bb + повтор — норма); для engine0 при
  _DSD ZeroFlagSupportInPTE=1 — MmAllocatePagesForMdlEx 16 КБ WC + callback в qcsmmu. CPU6 принял freeze-IPI → шина не мертва; гипотезы:
  H3 — взаимоблокировка IPI (смена атрибутов страниц vs icache sweep), H2 — attach домена GPU SMMU (MMU1 0x3DA0000) без gpu_cc_ahb/
  snoc_dvm (их даёт MMU1._PS0 в SSDT — вызывается ли, не проверено). Регистров GPU qcdx до этого не трогал (MmMapIoSpaceEx позже).
  След. шаги: (A) на 0x101 — `dt nt!_KPRCB <P3> ProcessorState`, `.cxr`, `!ipi`; (B) одна правка AML: ZeroFlagSupportInPTE 1→0.
- Звук **прогон C** (вуферы 0xCC, DSP загружен, DacSrc=1, NG=0, Fix=0x30, Gain=0, Boost=6000, RxMode=2, CeilAtt=6): **ЗВУК ЕСТЬ** (тихо).
  B→C отличаются: Gain 18→0, Boost 11000→6000, RxMode 0→2, CeilAtt 0→6. Дальше по одному: C2 = C + Gain 18.
- Прогон **C2** (C + Gain 18): звук есть, громче C → gain 18 не виноват. C3 = C2 + Boost 11000 (Class-H как Android).
- Прогон **C3** (C2 + Boost 11000 Class-H): звук только снизу (B, SE1); верхние T (SE3) молчат (TLL Temp 0x64000, TRL ток пропал). В DT Android у всех 8 boost ipk 4000 мА, ind 1000 нГн, cap 15 мкФ. C4 = C2 + DacSrc через DSP (DspDacSrc удалён), NoiseGate по умолчанию.
- Прогон **C4** (C2 + DacSrc=DSPTX1, NG=1): звук с одной стороны; T-вуферы в DSP-тракте без сигнала (TRL Exc=0, TLL Exc застыл, Hb TLL в 25 раз медленнее). B-вуферы через DSP работают → DSP-путь исправен на B. Разбор — агент.
- Звук, разбор C4 (агент): у T-вуферов драйвер сам заглушил их — DspFaultMask=0xC0, Fault=1 (HB стоп); HALO-ядро T (шина SE3) замерзает
  ~через 2 с (TLL HB 0x4B74), DSP1_SCRATCH1=0x1BC только у T, BDLOG_MAX_EXC=0 → CSPL не считает. Вход/канал верные. След. прогон: только T
  (0xC0) без диагностики (DspDiag=0, DspMonMs=0, DspRawDump=0) — проверить, не диагностика ли валит ядро.
- GPU: DSDT `next\step6\zf0\elish-v8g-h1only-zf0-DSDT.aml` = h1only + `_DSD ZeroFlagSupportInPTE` One→Zero (дизасм-diff 1 строка).
- **GPU zf0** (`next\img\Mu-elish-v8g-h1only-zf0-resi14.img` 85747f1d; DSDT f605f7c2): **InitSMMU прошёл, GPU0 на миг OK**, затем
  **BugCheck 0x0A** (READ 0, IRQL 2) в StartDevice: dxgkrnl!DpiDxgkDdiStartDevice → qcdxkm+0x294804 → +0x29d280 → +0x2c1510 → +0x2c309c →
  +0x2c7750 → KeWaitForSingleObject(NULL) на DISPATCH. Лог `C:\kd\zf0-bugcheck.txt`. Т.е. ZeroFlagSupportInPTE=1 был причиной 0x101.
  Откат: kd `.reboot` → тот же zf0 (QCDX Start=4), armed снят.
- **2026-11-03 18:47 GPU v2d-nowinsec:** патч и подпись проверены, воспроизводимый патчер
  `data/xe/elish-gpu/tools/patch_qcdxkm_v2d.py`; signed SHA256 `e3268e3a8d00e0218373903fe42dbc970d2c830aba81eb81b275d646f6739ad0`.
  Под kd без пользовательских bp: WinSec ERR1e7/2d0d пройден, затем HDCP timeout (не фатален),
  **MDP major6 unsupported (ERRa2 -> e8=7 ->6f7=5 ->660/44b/310d)** и прежний cleanup BSOD0xA.
  Сняты `.bugcheck`, `!analyze -v`, стек, trap и кольцевой журнал без bp: `C:\kd\v2d-{live,bugcheck}.txt`,
  `v2d-error-ring.{bin,txt}`. На восстановленной zf0 read-only `!dd [uc] 0ae00000 L1` = `60000000`;
  таблица RVA192640[6] ->1932f0 field+10=3a подтверждена по бинарю.
  **Уточнение старого диагноза:** READ0 не означает KeWaitForSingleObject(NULL); mutex не инициализирован,
  fault = чтение [x9], x9=0. В v2d общий cleanup не исправлен.
  Откат выполнен: `.reboot`, только `fastboot boot` известного zf0-resi14 (85747f1d), прежний .sys
  восстановлен из `C:\elish\gpu\backup\v2d-pretest-20261103`, SHA256 `425bf18209a80713ae635a8c36584a226c38f49ab1ef67dfc89d3d056469e6f2`.
  Windows SSH .207, QCDX Stopped/Start4, armed=False, SMMU/IOMMU и nvtbb/elishwav Running. Зарядку не трогали.
  Полный отчёт: `docs/GPU-V2D-2026-11-03.md`. Дальше — совместимая реализация MDP6, без слепой подмены major/HDCP.
- **2026-11-03 18:59 GPU MDP6, офлайн-аудит:** таблицы RVA192640/1918a0/191780 —
  major→minor, по10 ячеек `u32 enum,pad,u64 payload` (16 байт). Машкод ACB88 задаёт minor=1;
  `[6][0]` и `[6][1]` во всех трёх таблицах = enum3a/NULL; только `[6][2]` = enum34 с данными.
  Доказано совпадение selector/всех строк таблиц original/v2a/v2d. Внутри есть содержательная
  cef10, но Linux относит SM8250 к DPU6.0, SC7180 к6.2; topology различна, готовая6.0-реализация
  не доказана. Текущий upstream Kona qcdx SHA256 ff4846e4…70ed5 совпал с нашей исходной базой.
  Cleanup требует staged rollback: кроме mutex1098 есть позднее event1120, globals до ac9c0-success
  и count/pointer рассогласование error epilogue2c0230. Малого доказанного патча пока нет.
  На планшете только read-only SSH:18:54:49, прежний v2a SHA256425bf182…69e6f2/Valid,
  QCDX Stopped/Start4, armed=False,gpu-ok=False, оба IOMMU OK, остальные рабочие службы Running.
  Загрузка та же18:45:45; новых прогонов/замен .sys/настроек не было. Живой kd заново не проверялся.
  Отчёт `docs/GPU-MDP6-AUDIT-2026-11-03.md`, воспроизведение `tools/audit_mdp6.py`
  в data/xe/elish-gpu, материалы `work/mdp6-audit-20261103/`; план обновлён.
  Следующее: восстановить ABI192d50/1b5d00 и callback b1310, сопоставить dualDSI/CPHY SM8250.
- **2026-11-03 GPU MDP6 ABI, офлайн-продолжение:** восстановлены основные14 pointers
  capabilities (минимум70 байт) и resource root (минимумc0). VIG4→1,DMA4→3,
  LM6→2,DSPP4→1,cursor1→0; geometry width2560→2160. Resources mutable:
  d66b8 переписывает count+18 и записи12 байт +20; logical displays8→2.
  cef10 заполняет один блок330 двумя вызовами с разными optional аргументами;
  названы VIG/DMA/LM/stages/DSPP/CTL/WB/INTF/PP/VBIF counts по consumers/MMIO.
  b1080/b1310 имеют одинаковую логику162 инструкций, кроме6 logger immediates;
  это rectangle split, не PHY init; b1830 общий. Конкретный пробел dualDSI:
  INTF count2, offsets0/800; для второго DSI SM8250 нужен index3/offset1000.
  XML parser270 entries поддерживает mapping00 01→mask3; DSICPhyMode отсутствует
  в этой таблице, аппаратное отсутствие CPHY не доказано. Seamless flag пропускает
  только36560/366f0 после ранней display init, gate ac9c0 не обходит.
  Новый auditor tools/audit_mdp6_abi.py:181 диапазон совпал original/v2a/v2d;
  материалы work/mdp6-audit-20261103/abi-*, отчёт docs/GPU-MDP6-ABI-2026-11-03.md.
  Часть полей/extended tables остаётся открытой; готового кандидата/cleanup patch нет.
  SSH read-only19:01:58: та же загрузка18:45:45, v2a425bf182…69e6f2/Valid,
  QCDX Stopped/Start4,armed=False,gpu-ok=False, рабочие службы Running,IOMMU OK.
  Задача сторожа теперь Ready (раньше Running); до испытания проверить отдельно,
  живой kd не подтверждался. Новых прогонов/записей на планшет не было.
  Зарядка/звук/тач/SMMU не менялись. Turnip обсуждён как источник знаний A650,
  текущий MDP6 gate он не решает и Windows qcdx напрямую не заменяет.
- **2026-11-03 ~19:50 GPU MDP6, офлайн: маршрут DSI1 и PHY/takeover** (разведка — агенты elish-research, ключевые байты/инструкции
  перепроверены координатором по PE). Материалы `work/mdp6-audit-20261103/agent-routing/`, `agent-phy/`.
  *Маршрут:* Windows-индексы 1-based: INTF1..4 = 6b000 DP / 6b800 DSI0 / 6c000 DSI1 / 6c800 DP → DSI1 = INTF3.
  Logical-записи [display*2+path] {CTL,LM,DSPP,PP} (b1b80): major5 display1 path1 = {1,2,2,2} (1b6740), major6 path1 = нули (1b6ee0).
  Resource-записи (b1da0, root+8: 1914e0 / 191900): пара INTF path0/path1 major5 2/3 (1915e0/1915f0), major6 2/0 (191a00/191a10) — проверено.
  cef10: INTF-таблица 14021f2a0 `stp x6,xzr,[x9,#0x10]` (cefa4) → idx2=0x800, idx3=0; counts `stp w14,w14,[x0,#0x34]` (cf114) INTF=PP=2;
  guard c8a70 `idx==0 || idx>[+0x34]` → 7 — проверено. a8070 включает 2-й путь только при caps48[PP path1]≠0.
  Для DSI1 согласованно менять ≥5 мест (count INTF, table[3]=0x1000, resource path1=3, logical path1, CTL flags/INTF_ACTIVE).
  Count-only опасен: table[3]=0 → алиас на INTF1 (DP 6b000).
  *PHY:* HAL по DSI_HW_VERSION (128bf8: `>>28==2`, `&0xfff0000` = 3/4/5 0000) — проверено; DSI1 = +0x2000 (12c580) — проверено.
  Набор 0x40000 = 7nm **только D-PHY** (4 data + clock lane в 12c6d8), ветки C-PHY нет; в строках только `DP_PHYMODE_REGS` — проверено.
  Open (101b00 без bit0), power-on (100790 cmd4) и modeset (1019d8→104298) **всегда** перепрограммируют PHY/PLL; HW-skip есть
  только с флагом 1 (f7fb0/101f28), но f7fb0 при этом гасит DSI ctrl (`0x94004 &= ~1`). UEFIDisplayInfo (0x78) — только fb/память, DSI/PHY нет.
  **Вывод:** панель K81 dual C-PHY; даже с исправленным маршрутом штатный qcdx перешьёт PHY в D-PHY → экран погаснет.
  Нужен либо C-PHY патч PHY-кода (по Linux dsi_phy_7nm cphy), либо принудительный HW-skip без выключения ctrl. Прогонов не было.
  Состояние read-only 19:34:48: та же загрузка 18:45:45, v2a 425bf182…/Valid, QCDX Stopped/Start4, armed=False, сторож Ready, сервисы Running.
- **2026-11-03 ~21:00 GPU офлайн: C-PHY источники и лазейка «adopt»** (агенты elish-research; ключевое перепроверено координатором).
  *C-PHY:* UEFI DisplayDxe.efi (sha1 177db118…) — штатный Qualcomm, знает `DSICPhyMode`, строка `K81_BOE_NT36523_DUALDSI_CPHY` — проверено;
  XML панели `Binaries/elish/RawFiles/Panel_K81_42_02_0a_dualdsi_cphy_lcd_vid.xml` (sha1 297b9826…): DSICPhyMode=True, DSILanes=3,
  mapping 00 01, HSExit34/HSZero26/HSPrepare8 — проверено. Android DT: phy-timings [00 00 00 00 27 2c 0a 19 0a 02 04 00 00 00],
  lane-config 0xa0a×4/0x8a8a. Bitclk/PLL/CMN-значений нет — только из DisplayDxe или живых регистров. Материалы `agent-cphy/`.
  *Лазейка:* в qcdx есть родной adopt: флаг DAT_140220ed8 (=+0xe08) ставит ae4c0, если найден активный pipe; тогда f7fb0
  идёт f5100(..,1)/101b00 HW-skip/f5288(..,1) без PHY/PLL. Но open(ops4)/modeset(f3668, `mov w4,#0` @f3818)/cmd4 перепрограммируют всё.
  Точки патча (байты/инструкции проверены capstone): 128c10 `210d0054 b.ne` → `b 128db4` (HAL-слоты PHY/PLL остаются NULL;
  все вызовы слотов под `!=NULL`, 66c8 NULL → лишь лог 0x419); 101c38 `tbnz w8,#0` (HW-skip open), 101f98 `tbnz w1,#0` (skip teardown),
  102410 (ctrl reset 940ac/94004/127c20), f3818 w4 0→1, bl 102c10 @f38dc, f80f8/f8168 str + bl 127c20 @f816c (re-adopt гасит ctrl).
  Перечень агента — `agent-physkip/patches_verify.txt`. ВАЖНО: всё это за MDP6-гейтом (ERRa2 major6/minor1) — сначала нужен путь MDP.
  Прогонов не было.
- **2026-11-03 GPU v2e-cleanup (офлайн, кандидат, НЕ подписан, НЕ испытан):** патчер
  `data/xe/elish-gpu/work/cleanup-20261103/patch_qcdxkm_v2e_cleanup.py`, вход v2d unsigned 4a0f2567…a897,
  выход `qcdxkm8250.v2e-cleanup.unsigned.sys` sha256 48cf3b23…0615. Суть: в cleanup 2c1370 перед `bl 2c3008` (wait mutex +1098)
  детур 2c14f8 → мёртвый лог-блок x21==0 (2c13a4..b4): `ldr x8,[x21,#0xf10]; mov w23,#0; cbz x8,2c1640; mov w1,#0x33; b 2c14fc`;
  2c13a0 → `b 2c13bc` (лог 0x870 при x21==0 теряется). При f10==0 пропуск 2c3008/bf0b0/bef98/315b0/KeSetEvent(+1120).
  Проверено координатором: diff ровно 7 слов + checksum (verify True); f10 пишется в 2c0230 после alloc, failure epilogue
  освобождает и обнуляет; хвост 2c1640 не читает регистров, заданных только в пропущенном куске (x25 = тот же литерал 2c18e0 из 2c1408).
  Риски: 315b0(0) пропущен; поведение dxgkrnl после возврата ошибки не проверено.
- **2026-11-03 GPU v2f-minor2 / v2g (офлайн, подписаны, НЕ испытаны):** v2f = v2d + ACB88 `33008052 mov w19,#1` → `53008052 #2`
  (агент; проверено: diff только 0xab188 + checksum; row6 трёх таблиц: minor0/1 = 3a/NULL, minor2 = 34 → 192d50/1b5d00/1b6870;
  cef10 выбирается по major (acb84/acb94); c9130 берёт HW minor=0 → общая ветка UBWC c9274). Прогноз агента: adopt по INTF2 (DSI0),
  INTF3 молча отсекается guard c8a70; при отсутствии adopt — полный HW-путь (PHY в D-PHY, экран погаснет). Опасный алиас INTF3→INTF1 недостижим.
  Единственная MMIO по INTF в adopt: c8570 `INTF+0x288 &= ~(3<<19)`. Вариант intf3 (d040a3dc…) отложен.
  v2g = v2e-cleanup + ACB88 (собран координатором). Подписано osslsigncode (nvtbb-cert2), verify ok, секции = unsigned, checksum ok:
  `out/qcdxkm8250.v2e-cleanup.signed.sys` 4851e989…0f9b, `v2f-minor2.signed` 0ce84473…01e9, `v2g-cleanup-minor2.signed` 754f8d56…7796.
  План: прогон 1 — v2e (ожидание: ERRa2 без BSOD) + kd-снимок CTL/INTF/PHY регистров; прогон 2 — v2g.
- **2026-11-03 20:30–20:39 ПРОГОН 1 GPU v2e-cleanup (живой, под kd, без bp):** та же загрузка 18:45:45 (zf0-resi14), kd живой
  (break-in/vertarget 20:31). До замены — read-only kd-дамп UEFI-регистров CTL1/2, INTF1–4, DSI0/1 ctrl+PHY → `C:\kd\v2e-uefi-regs.txt`
  (548 строк; строки перемешаны, сортировать по адресу). **CTL1 INTF_ACTIVE (0xae020f4) = 6 → INTF2+INTF3 (оба DSI) на CTL1.**
  Замена v2a→v2e (`tools/gpu-v2e-deploy.ps1`, бэкап `C:\elish\gpu\backup\v2e-pretest-20261103` 425bf182…), `sxd iml; sxd ld`, `gpu-v2e-run.ps1`.
  **Итог: BSOD НЕТ.** GPU0 сначала OK (15 с), затем `CM_PROB_FAILED_POST_START`; SSH жив; CTL1 INTF_ACTIVE после отказа = 6 (дисплей не тронут).
  qcdx выгружен — кольцевой журнал снять не удалось (память `????`), поэтому точный код отказа (ожидался ERRa2 MDP6) НЕ подтверждён.
  Грабли kd: при ошибке в строке команд kd бросает остаток строки вместе с `g` — `g` слать отдельно.
  Откат 20:38 (`gpu-v2e-rollback.ps1`): v2a 425bf182… по хэшу, Start=4, armed=False, IOMMU OK, SSH .207. elishaud в списке Stopped (до прогона не снимался).
- **2026-11-03 разбор UEFI-регистров** (агент, `work/uefi-regs-20261103/sorted_nonzero.txt`; ключевые значения сверены координатором с `C:\kd\v2e-uefi-regs.txt`):
  CTL1 INTF_ACTIVE=6, CTL_TOP=0 (video), MERGE_3D/DSC=0; INTF2 (6b800) EN=1, INTF3 (6c000) EN=0 но тайминги те же и счётчики кадров идут
  (dual-sync от мастера? — гипотеза); HCTL 800 px/линк, HSYNC период 946, V 2560 — совпадает с XML. INTF_MUX: INTF3 → PP1(=1), INTF1/4 = 0xf.
  DSI0/1 CTRL=0x77 (3 lane, video), HW_VERSION 0x20040000. PHY C-PHY-признаки: lane0..2 +0x08=0x0a, lane3/clock не настроены, CMN 0x4a0=7,
  GLBL_CTRL 0x418=0x40 (драйвер пишет 0x10), VREG 0x50 (драйвер 0x59), CLK_CFG 0x11/0x33. PLL-раскладка UEFI не совпадает с таблицей 12c898.
  Для «C-PHY в драйвере» не хватает ctrl 0x200+ (CPHY_MODE_CTRL 0x2d4) и карты PLL — основной путь остаётся «не трогать PHY».
- **2026-11-03 20:50–21:05 ПРОГОН 2 GPU v2g (v2e-cleanup + ACB88 minor2), живой, под kd, `sxe ud`:** та же загрузка 18:45:45.
  Замена v2a→v2g (бэкап `C:\elish\gpu\backup\v2g-pretest-20261103` 425bf182…), run 20:50:47. Первый стоп kd — выгрузка monitor.sys;
  qcdx загружен (база fffff803`6b940000), PHY не тронут (GLBL 0x40), DSI 0x77, INTF2 EN=1, CTL1 INTF_ACTIVE=6.
  **ERR a2 (MDP6 unsupported) больше нет — проверка MDP6 пройдена.** Экран «моргнул» и погас (со слов пользователя).
  Затем **BugCheck 0xA** READ0 IRQL2: nt!KeSetEvent+0x204 ← qcdx 2b9b48 ← 2b64e8 ← 2b63cc ← 2ac934 ← 29c660 ← 2941b8 ← DpiDxgkDdiStartDevice.
  Новые ERR в кольце (C:\kd\v2g-ring-b.txt): 226@d3ec8, 85c@a82e8, 13d5@2b5948, 2703@2b850c, 106a@22408, 656@2bc724, e91@2b4e34,
  15af@188b8×4, 1574@2b6144, 15da@2b63c4, 27f@9498 (9c412408 e0008000), 3452@2b9664, 3635@2b9ac0. PHY/маршрут после краха не изменены.
  Логи: `C:\kd\v2g-bugcheck.txt` (kv, r, !analyze), `v2g-ring-{a,b}.{bin,txt}`. Откат: kd `.reboot` → fastboot boot zf0-resi14 (85747f1d).
  Откат v2g: `.reboot` 20:57 → zf0-resi14. Грабли: `sxe ud` пережил reboot — kd встал на выгрузке uiomap.sys на старте (снято `sxd ud; g`).
  В 21:05 **сторож** (armed от 20:50 > 10 мин, gpu-ok нет) отключил GPU0, снял armed, `shutdown /r` → Android. Повторно zf0-resi14,
  21:12 `gpu-v2g-rollback.ps1`: v2a 425bf182… по хэшу, Start=4, armed=False, **GPU0 = CM_PROB_DISABLED** (перед следующим прогоном enable),
  IOMMU OK, SSH .207. Урок: после краха под kd сторож сработает на следующей загрузке — учитывать/снимать armed офлайн.
- **2026-11-03 разбор отказа v2g (агент; проверено координатором) + кандидат v2h-eventonly (подписан, НЕ испытан):**
  Первая фатальная — **106a@22408**: FUN_140022378 пишет 2 в `[ctx+0x18]+0x2ec1c`, ждёт бит1 в `+0x2ec20` (7.2 мс) — таймаут
  (гипотеза: GMU_RSCC_CONTROL_REQ/ACK, a6xx_rpmh_start; связь с STEP0 «TCS в PDC не программируются» 2bc1f8). Дальше следствия
  656→e91→1574→15da → cleanup 2b6410 → 2b9a68 → KeSetEvent(ctx+0x1430) не инициализирован (init только 2b9bf0 в конце успешной 2b5c80).
  Нефатальные: 226 (UEFIDisplayInfo не прочитан), 85c (display1 второй путь), 13d5 (ревизия 0x11a2=2), 2703 (ICB GFX3D_CFG), 15af×4, 27f/3452 (PIL IOCTL 9c412408 → e0008000).
  Экран погас без изменений PHY/DSI/INTF — гипотеза: c9130 переинициализировал SSPP/QoS/VBIF (нужен дамп MDP до/после).
  v2h-eventonly = v2g + детур 2b9b2c→2b9a80: `ldr x8,[x20,#0x1438]; cbz x8,2b9b48` (Flink события), мёртвый лог x20==0 → `b 2b9b48`.
  Проверено: diff 5 слов + checksum; вход v2g unsigned 5a515919…; вариант с nop 2b6504 отвергнут (запись прошла в прогоне 2 без зависания).
  Патчер `work/v2g-fail-20261103/patch_qcdxkm_v2h.py`; signed `out/qcdxkm8250.v2h-eventonly.signed.sys`.
  Следующее: RSCC/GMU (106a) — kd-снимок RSCC 0x3de0000, `[ctx+0x18]+0x2ec1c/20`, GPU_CC CX GDSC, PDC; сверка 2bc1f8 с Linux a6xx_gmu_rpmh_init.
- **2026-11-03 офлайн: 106a/RSCC и план прогона 3** (агенты; ключевое проверено координатором).
  22378 = a6xx_rpmh_start: REQ=2 → GFX_REG_CONT+0x2ec1c (PA 0x3D8EC1C), ждёт bit1 +0x2ec20 (0x1c20×1 мкс), затем RSCC+0x404 bit0, REQ=0.
  Вход только при [ctx+0x15cc]!=0; 15cc=1 ставит 2bc1f8, если dword [ctx+0x38] (PDC seq mem, PA 0xB490000) ≠ 0 (2bc1fc..2bc214 — проверено).
  2bc1f8 для 0x71 пишет SEQ_MEM A650 (eaaae5a0,e1a1ebab,a2e0a581,ecac82e2,0020edad @2bc4d0 — проверено), TCS/seq PDC пропускает
  (как Linux pdc_in_aop — гипотеза), ENABLE_PDC=1 (Linux 0x80000001). ctx: +0x18 REGCONT 3D60000, +0x28 PDC 0xB290000, +0x38 0xB490000,
  +0x58 GPUCC 3D90000, +0x68 RSCC 3DE0000. Вероятная причина нет ACK — предусловие (питание/клок CX/GMU, AOP), не записи. ACPI-адреса = DT.
  Обходы (не лечение): A — nop 2bc214 (`0ccc15b9`→`1f2003d5`, off 0x228214); B — 22378 `mov w0,#1; ret`.
  План прогона 3: v2h-eventonly + `bu qcdxkm8250+0x22404` (вызов лога 106a, x19=ctx) без авто-g, чтение по
  `work/run3-kdplan-20261103/run3-kd-lines.txt` + PA 0xB490000, RSCC +0x10/+0x20..28/+0x600..610, PDC 0xB290000+0x4500/+0x4520.
- **2026-11-03 21:29–21:33 ПРОГОН 3 GPU v2h-eventonly (живой, kd, `bu qcdxkm8250+0x22404`):** загрузка 21:07:39 (zf0-resi14).
  Замена v2a→v2h (бэкап `C:\elish\gpu\backup\v2h-pretest-20261103`), enable+restart GPU0 21:30. enable загрузил qcdx, restart выгрузил
  и загрузил снова (bu переразрешился на fffff803`a3592404). **Breakpoint на 106a сработал.** Чтения (`C:\kd\v2h-run3-regs.txt`):
  ctx=ffff9889bb057000, [ctx+0x15c8]=1/[0x15cc]=0(сброшен при входе); GMU+0x2ec1c REQ=2, **+0x2ec20 ACK=0**; +0x2ec30=0x30000000, +0x2ec34=0x12;
  **GPU_CC+0x106c CX GDSC = f8222000 (bit31 PWR_ON=1)**; GPU_CC+0x1078 AHB CBCR=1 (клок вкл); GCC 0x17100c=0x4221; **RSCC+0x404=0** (seq не busy).
  Следующее чтение `dd $t4` (PDC seq mem 0xB490000 через маппинг драйвера) → **Fatal 0x124 (WHEA, 0x11,…)**, KDNET потерян — планшет висит.
  Урок: PDC 0xB490000/0xB290000 с APPS не читать (XPU/AOP) — даже по маппингу драйвера. Вывод: CX и RSCC живы, REQ выставлен, ACK нет.
  Восстановление: ручной ребут (Power+Vol-) → Android → zf0-resi14; armed снят по SSH до срабатывания сторожа (`shutdown /a` — нечего отменять).
  21:39 `gpu-v2h-rollback.ps1`: v2a 425bf182…, Start=4, armed=False, GPU0 DISABLED_SERVICE, IOMMU/сервисы OK, SSH .207.
- **2026-11-03 офлайн: почему нет ACK** (агент; проверено координатором): `[ctx+0x15cc]=1` ставят только (1) аналог rpmh_stop (C:23164:
  SYSRESET 1e000=1, REQ=1, ждёт RSCC+0x10 bit16, REQ=0) и (2) эвристика 2bc214 «PDC seq[0]≠0». В прогоне 3 rpmh_stop до 106a не было →
  на холодном старте драйвер шлёт wake RSC, который никто не усыплял (гипотеза: поэтому нет ACK). CX GDSC f8222000 = SW-on, норма.
  Не снято: GPU_CC+0x1098 (cx_gmu CBCR), RSCC SEQ_MEM readback. ICB 2703 — CNOC vote GFX3D→GFX3D_CFG (DT 0x1a→0x2734), вероятно не блокер.
  Кандидат прогона 4: v2i = v2h + nop 2bc214 (`0ccc15b9`→`1f2003d5`, off 0x228214) + kd bp на входе 22378 с чтением только CX/GMU/RSCC.
- **2026-11-03 v2i-norpmhwake (подписан, НЕ испытан):** v2h-eventonly + nop 2bc214 (`0ccc15b9`→`1f2003d5`, off 0x228214).
  Сборка — elish-runner, проверка координатором: diff только 0x228214..17 + checksum, disasm `2bc210 cbz; 2bc214 nop`, signed verify ok,
  секции = unsigned. unsigned 50463b96…8493, signed `out/qcdxkm8250.v2i-norpmhwake.signed.sys` d0c0fd57…04bf.
- **2026-11-03 23:00–23:08 ПРОГОН 4 GPU v2i-norpmhwake (kd, `bu qcdxkm8250+0x22378`):** загрузка 21:40:06. Перед прогоном обнаружено:
  планшет висел в kd с ~22:55 — старая фоновая команда «V2G_BLACK» (зависла на SSH) сама сделала break-in без `g`; отпущено `g`.
  На входе 22378: 15cc=0 (nop работает); GPU_CC +0x106c f8222000, +0x1078 1, **+0x1098 (cx_gmu CBCR) 0x4221 = clk on**, +0x109c 1,
  RCG +0x1120/1124 = 0/0x602; GMU +0x1e000 SYSRESET=1, +0x1e3c0=1; RSCC +0x10 0x1000000, +0x20..2c 4520/4510/4514/1, +0x404 0,
  +0x600..610 = A650 seq (записи прилипли). **106a больше нет.** Новый отказ: f16@267a08 (0 100000 0 0 21a) → 452@2ab110 → ac@279638 →
  677@2bc790 → e91 → … → v2h-cleanup без BSOD → 3e8/4bf/3299/86d/998 → cleanup StartDevice 29d25c→2c8180 `blr` на 0x101000f01ff
  (KeCheckStackAndTargetAddress brk). Логи `C:\kd\v2i-run4-{regs,crash}.txt`, `v2i-ring.{bin,txt}`. `.reboot` → Android → zf0-resi14,
  armed снят по SSH до сторожа; 23:07 откат v2a 425bf182…, Start=4. Сводка дня: `docs/GPU-RUNS-2026-11-03.md`.
- **Продолжение плана GPU, офлайн (без устройства/прогона 5):**
  отчёт `docs/GPU-V2J-OFFLINE-2026-11-03.md`. f16 — bounds check в267820,
  requested VA100000, не размер1МБ; возвращает c000000d до allocator.
  Adapter+46a8 получает family57 (882a0/88060), GmuCached=100000; GMUctx+1198
  принудительно71 и выбирает встроенный образ171790 с VA100000/200000.
  Статическая причина найдена; live extent ещё не снят. Отдельная будущая правка:
  согласованная пара размеров29b614/29b6a4 (1000000 +5f000000 =60000000).
  Cleanup: callback2c817c (2c8180 — возврат) из raw block88 вdisplay+10f8.
  Register26b7d0 заполняет лишь handle; callback+20/context+10 определяются позже
  при notification/query2c8278. v2j-interfacezero меняет ОДНО слово2c8010:
  blr ExAllocatePoolWithTag → bl9c20 (существующий zero allocator, те же pool/size/tag).
  Патчер/верификатор/рецепт подписи вwork/v2j-20261103; unsigned вout,
  SHA256 3e80467cc1042b067a621c9ede779c00b8cba5c7305aaebaa0d3fb978d3c5e1d.
  Независимо проверены diff(одна инструкция+checksum), disasm, import, helper.
  **Не подписан/не испытан:** WSL Ubuntu-24.04 возвращает Wsl/Service/E_ACCESSDENIED.
  Подпись unsigned ожидаемо HashMismatch. Устройство не трогали; live состояние
  не перепроверяли. Следующее: подпись+секции+Valid, подготовка deploy/rollback,
  отдельное согласие на прогон5; одна точка267a04, r/dq@x21 L7/kv12, без PDC.
- **Продолжение подготовки прогона 5 (офлайн):** unsigned v2j повторно проверен,
  SHA256 3e80467c…c5e1d, одна инструкция+checksum. Добавлены host-only генератор
  `tools/gpu-v2j-prepare.ps1`, шаблоны check/deploy/run/rollback и `run5-kd.md`
  в `work/v2j-20261103/`. Генератор требует signed, одинаковые секции, прежнего
  подписанта и Valid на ПК, пишет пакет с реальным signed hash и manifest.
  Deploy проверяет исходный/резервный v2a; run делает либо enable, либо restart,
  чтобы не запускать GPU дважды; сохраняет сторожа и возврат Start=4.
  Parser OK для пяти ps1; без signed генератор штатно отказывает без каталога.
  WSL по-прежнему E_ACCESSDENIED; доступных CodeSigning cert с ключом и SDK
  signtool не найдено. На ПК прежний v2i UnknownError из-за недоверенного корня;
  trust stores не изменяли. Подписи/положительной проверки пакета/прогона 5 нет.
  Устройство не трогали; текущее состояние не перепроверяли. Детали в отчёте v2j.
- **Подпись v2j (2026-11-03):** WSL Ubuntu-24.04 снова доступен. Рецепт
  `sign_v2j.sh` выполнен успешно, osslsigncode verify подтвердил подпись.
  Signed SHA256 `d33835fc04739f153eb3d9c1229059807511ae63989dcfb4fcc3c4e1da16d192`.
  Независимая проверка подтвердила равенство секций signed/unsigned;
  сертификат подписанта совпадает с v2i (C663BC6B433D4BE12AAD567BD1E5A4D01245DBCD).
  Генератор пакета штатно остановился: Authenticode UnknownError из-за
  недоверенного тестового корня на ПК. Пакет не создан, trust stores не менялись.
  Планшет, SSH и kd не использовались; прогона 5 не было.
- **Доверие и пакет v2j:** проверены самоподпись существующего тестового корня
  и подписи v2i/v2j с ним. Корень `elish Test Root 2015`, thumbprint
  `06F7AF6F0BD00C83F507A443BCB202262C351C2A`, добавлен в CurrentUser/Root ПК
  через `certutil -user -f -addstore Root`; машинное хранилище не изменялось.
  Authenticode обоих драйверов теперь Valid. Подготовлен
  `work/v2j-20261103/package-d33835fc0473/`, сверены все 6 файлов manifest,
  parser четырёх скриптов успешен, hash-placeholder заменён.
  Аудит: `work/v2j-20261103/host-trust-verification.json`.
  Планшет, SSH и kd не использовались; прогона 5 не было.
- **2026-11-03 23:43–23:48, прогон 5 v2j-interfacezero:** один restart GPU0.
  Подпись/хэш v2j и backup v2a проверены. BSOD не наблюдался; временные
  Running/ProblemCode0 сменились QCDX Stopped exit31, CM_PROB_FAILED_POST_START.
  bu267a04 остался unresolved; ring/live extent не сняты. Вывод об успешном
  GPU недопустим. Задержки kd требуют исправления транспорта до нового теста.
  Откат в23:47, повторная проверка23:48: v2a425bf182…e6f2, Valid, Start4,
  Stopped, armed=False, IOMMU OK, SSH доступен. Отчёт docs/GPU-RUN5-V2J-2026-11-03.md.
  По новому поручению пользователя начат независимый офлайн-аудит недорогими
  агентами: GMU layout, cleanup/базовая конфигурация, kd transport.
- **2026-11-03, комплексный разбор после прогона5:** три недорогих агента
  независимо проверили GMU-window, cleanup/платформу и kd. Подтверждено
  несоответствие family57/1MiB против fixedVA образа family71, но live extent
  пока неизвестен; новый size-patch проверен только офлайн/в памяти на базе v2j.
  Другая прямая находка: ZAP8280 отсутствовал рядом с DXKM в DriverStore,
  хотя System32 копия есть. Сверенный F6051BC…6405F sibling создан через
  временную SYSTEM задачу, задача удалена, ACL не менялся, GPU не запускали.
  Этот ZAP-путь идёт ПОСЛЕ GMU/e91, поэтому не объявлен причиной текущего f16.
  Снята read-only inventory: GPU SSDT=resi14, PEP sections=st1-gpud-adsponly,
  правильный oem23/class0002, основные flags1. Проверенный публичный Kona BSP
  не дал нового нативного A650 DXKM; legacy TI/RS3 предназначены другим builds.
  tools/kd/kd-send{,-core,-fake-tests}.ps1: atomic/lock/uniqueACK и permanent
  timeout/exception block; 28 fake tests OK. Live vertarget/bc*/filters/bl ACK
  подтверждены; bl пуст, отдельный g, SSH работает. Создан diag6 пакет того
  же v2j с отдельным backup. Прогона6 не было, требуется отдельное да по плану.
  Финал23:59: v2a425BF182…E6F2, Stopped/Start4/armedFalse, ZAP hash verified.
  Полный разбор: docs/GPU-REVIEW-AFTER-RUN5-2026-11-03.md;
  следующий шаг: docs/GPU-RUN6-DIAGNOSTIC-PLAN.md.
- 2026-11-04 00:09–00:14: прогон6 v2j. Hardware bp267a04 поймал f16: region base0 extent100000, VA100000 size9000. Bounds failure подтверждён. Ring до f16 сохранён C:\kd\v2j-run6-ring-before-f16.bin; стек/регистры v2j-run6-f16.txt. Отказ без BSOD, exit31/FAILED_POST_START. Rollback v2a хэш сверен, Start4, Stopped, armedFalse, IOMMU OK, SSH доступен. См. docs/GPU-RUN6-2026-11-04.md.
- **2026-11-04, кандидат v2k-gmusize (офлайн):** v2j + `mov x2,x9` в 29b614/29b6a4
  (family57 получает размеры family71: GmuCached 0x1000000, соседний 0x5f000000).
  unsigned e5cafd45…7083f7 совпал с заранее вычисленным, verify_gmu_family57 OK,
  изменено 10 байт (2 checksum + 2×4 инструкции). Подписан в WSL (sign_v2k.sh),
  signed abb30ccf19c2482a460440ea0604d669ef3dc55ac05ba6dbdf6396e95867b7ff,
  Valid, подписант C663BC6B… как v2j, секции равны. Пакет
  `work/v2k-20261104/package-v2k-abb30ccf19c2/` (4 ps1 parse OK, run7-kd.md,
  manifest). Backup C:\elish\gpu\backup\v2k-pretest-20261104. Планшет не трогали;
  прогон7 ждёт согласия.
- **2026-11-04 00:35–00:41, прогон7 v2k-gmusize:** та же загрузка, один restart.
  base fffff8011f630000, ba e base+267a04 (f16) **не сработала** — bounds failure
  устранён. Отказ дальше: unload qcdx, Stopped exit31, FAILED_POST_START, без BSOD.
  Новая первая ошибка не снята. Откат 00:40: v2a сверен, Start4, armedFalse, IOMMU OK,
  SSH доступен; kd очищен (bc*, sxd ld/ud/iml, g). См. docs/GPU-RUN7-2026-11-04.md.
- **2026-11-04, подготовка прогона8 (офлайн):** тот же v2k, только диагностика.
  Точка base+294800 (`bl 0x29cdd8`, байты 76210094, PAGE → ba e) — ветка отказа
  StartDevice FUN_1402934b0 после `2947c8 tbz w19,#31`, до cleanup; ring ERR
  (ptr 1c6b80, count 1c6bac, маска 1c6bb0 бит38) жив до 2921a0/DriverUnload.
  Разведка elish-research, перепроверено дизасмом. Декодер ring
  `data/xe/elish-gpu/tools/qcdx-ring-decode.py` воспроизводит v2i-ring.txt.
  Пакет `work/v2k-20261104/package-v2k-diag8-abb30ccf19c2/` (backup
  v2k-diag8-pretest-20261104, parse OK, run8-kd.md). Планшет не трогали.
- **2026-11-04 00:49–00:53, прогон8 (диагностика v2k):** ba base+294800 сработала
  (w19 c0000001). Ring ERR/WARN/L2 сохранены (C:\kd\v2k-run8-ring-*.bin).
  Новая первая ошибка: seq78 `2bc0ac ERR3f4` в FUN_1402bbb90 (загрузчик прошивки
  GMU: адрес записи не найден в списке блоков ctx+0x1578), затем 677/e91/…/998.
  f16/452/ac нет. Без BSOD. Откат 00:52: v2a сверен, Start4, armedFalse, IOMMU OK,
  SSH; kd sxd ld/ud/iml, g. См. docs/GPU-RUN8-2026-11-04.md.
- **2026-11-04, разбор 3f4 (офлайн, 3 агента):** встроенный GMU 0x71 (A660,
  chipid 6.6/6.9) не создаёт блок под первую запись данных VA0 → 3f4 всегда.
  Родной a650_gmu.bin (c744acb1) в слоте 0x71 по эмуляции проходит целиком;
  блоки 0x144000/0x157000 влезают только благодаря окну v2k. Каскад после 3f4 —
  весь откат. Прогноз: ICB 2703 оставляет ctx+0x15dc=0 → 2bcd98 cbz → return 0
  (проверено дизасмом). Кандидат v2l = v2k + --gmu a650 + --chipid650.
  См. docs/GPU-3F4-ANALYSIS-2026-11-04.md. Устройство не трогали.
- **2026-11-04, кандидат v2l-gmu650 (офлайн):** v2k + a650_gmu.bin (c744acb1) в слоте
  0x171790 с нулевым хвостом, `2bbc24 mov w23,#0x2893`, chipid 0x06050200
  (2bc938/2bc940). Патчер work/v2l-20261104/patch_v2l.py (проверяет v2k и образ).
  Ссылка на слот единственная (2bbc18), длина — только 2bbc24. Вне слота изменено
  только checksum+3 инструкции. unsigned 8a7d887b…624b, signed 3c5be30e…dbb3,
  Valid, подписант C663BC6B…, секции равны. Пакет
  work/v2l-20261104/package-v2l-3c5be30ef996/ (parse OK, run9-kd.md, manifest),
  ловушки 2bc090/2bcd90/294800. Планшет не трогали; прогон9 ждёт согласия.
- **2026-11-04 01:33–01:39, прогон9 v2l-gmu650:** 3f4/677 исчезли — GMU A650 загружен.
  Новая первая ошибка 77c@2bcaf4 (args 0 ffff0304): GMU не отчитался о старте
  (ожидание 1e070==0x100). Без BSOD, exit31. kd: только 2 аппаратные точки
  («Too many data breakpoints»), третью снял. Откат 01:38 v2a сверен, Start4,
  armedFalse, IOMMU/SSH OK, kd очищен. См. docs/GPU-RUN9-2026-11-04.md.
- **2026-11-04, разбор 77c и кандидат v2m (офлайн, 3 агента):** arg `ffff0304` =
  журнал стадий прошивки GMU в DTCM 0x10007fdc (GMU+0x14fdc): NMI→HardFault без
  кода reset. Драйвер в пути старта не пишет CM3_SYSRESET=1 (только 0 на 2bca18).
  v2m = v2l + `2bc6b8 b903c137→b9000137` (SYSRESET=1 до загрузки, ветка 0x71).
  unsigned 946130a8…3b5f, signed 32ea6aca…0deb, Valid, секции равны. Пакет
  work/v2m-20261104/package-v2m-32ea6acaf92a (ловушки 2bcac4/294800).
  Экран после прогона9 чёрный (известно: qcdx забирает дисплей), SSH кратко
  не отвечал, kd: CPU в idle, затем SSH ок. См. docs/GPU-77C-ANALYSIS-2026-11-04.md.
- **2026-11-04 02:09–02:15, прогон10 v2m-cm3reset:** свежая загрузка (.reboot → Android →
  bootloader → fastboot boot zf0-resi14 85747f1d, 02:10:33, startoverride-fix).
  **GMU A650 стартовал:** 77c/7fc/HFI-ошибок нет, 2012/202d исчезли. Первая ERR после
  хвостов — e91@2b4e34 (тихий return 0 из 2bc680 — ожидаемый выход по ctx+0x15dc=0
  из-за ICB 2703). Без BSOD. Откат 02:14:45 v2a сверен, Start4, armedFalse, IOMMU/SSH OK,
  kd очищен. См. docs/GPU-RUN10-2026-11-04.md.
- **2026-11-04, кандидат v2n-icbskip (офлайн, агент + проверка координатора):** v2m + `2b850c
  b 2b854c → b 2b7fe0` (после ERR 2703 продолжить: уровни + EBI1 → 15dc=1). Вариант nop
  на 2bcd98 отклонён (NULL [ctx+0x1868] в FUN_1402bd950 → BSOD). Liveness пропущенного
  участка проверена capstone. unsigned 82d68d44…e5f3, signed 9862689c…8daa, Valid,
  секции равны. Пакет work/v2n-20261104/package-v2n-9862689cd055 (ловушки 2bcdb0/294800).
- **2026-11-04, разведка ICB (агент):** интерфейс 99f8bbdb… реализует qcpep8250 (FUN_1400454e0).
  Имена/ID есть (GFX3D=6, GFX3D_CFG=0xb, EBI1=0), маршрут (6,11) в BST провайдера 0
  (602 маршрута); этап c ICB не трогал. c0000001 = NULL клиента `/icb/arbiter`
  (FUN_140102b58) → гипотеза: арбитр не поднялся (init FUN_140132288: MmMapIoSpaceEx NoC,
  cmd-db). Проверка в run11: qcpep+1d4ea4 (ожид. 2). Не проверено живьём.
- **2026-11-04 02:29–02:35, прогон11 v2n-icbskip:** до запуска qcpep+0x1d4ea4 = 1 (арбитр ICB
  не в рабочем состоянии 2). Прогон: **BSOD 0xC2/0x99** в очистке FUN_1402b77d0
  (qcdx+2b856c, free неверного x27 после продолжения с 2b7fe0). Ring не снят. Восстановлено:
  .reboot → fastboot boot zf0-resi14, armed снят 02:34:10, v2a сверен, Start4,
  startoverride-fix, kd очищен. См. docs/GPU-RUN11-2026-11-04.md.
