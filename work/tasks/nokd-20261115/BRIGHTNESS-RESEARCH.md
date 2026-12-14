# Яркость при активном qcdx — отчёт исследователя (elish-research, 2026-11-15, завершён ~17:55; 28 мин 39 с; только чтение)

Устройство и ключи не трогались, сборок и подписи не было. Все RVA сверены по p1m (unsigned sha1 8a4871ab7b23), начала функций — по .pdata; декомпилят data/xe/elish-gpu/work/qcdxkm8250.c (sha1 4642e33a6088) — только контекст. Временные скрипты разбора исследователя: C:\Users\localuser\AppData\Local\Temp\claude\61877f75a4604995\322a6d26-5dc8-4f13-a8fa-e0b5ee6c79d8\scratchpad\ (strs.py, xref.py, orr.py, dis2.py) — scratchpad может быть очищен.

## Кратко
- elishbl принимает уровень только из реестра HKLM\SOFTWARE\elish\Brightness (DWORD 0..100).
- qcdx отдаёт Windows интерфейс яркости, но для BacklightType=2 (наш K81) пишет в подсветку только через I2C-ресурс дисплея из ACPI; у нас его нет ⇒ установка яркости молча ничего не делает.
- ACPI-метод не может передать уровень elishbl напрямую (служба не-PnP: ни Notify, ни OpRegion).
- Рекомендация: elishbl подписывается на \Callback\QCDXDL_BACKLIGHT_CHANGE, который qcdx сам рассылает после установки яркости (раздел 6).

## 1. Вывод (как в отчёте)
elishbl принимает уровень только через реестр HKLM\SOFTWARE\elish\Brightness (DWORD 0..100). qcdx сам отдаёт Windows интерфейс яркости (DXGK_BRIGHTNESS v1/v2/v3), но для BacklightType=2 (наш K81) железо трогает только через ACPI-метод BLCP, а BLCP вызывается лишь при наличии I2C-ресурса — у нас его нет, значит вызов молча ничего не делает. ACPI-метод не может «передать уровень elishbl» (служба не-PnP: ни Notify, ни OpRegion).

## 2. elishbl и BasicDisplay
- [факт] work/dev/backlight2/elishbl/elishbl.c (sha1 6a4a26f0d5d0) :8,230,251-257 — вход только ключ SOFTWARE\elish\Brightness + ZwNotifyChangeKey. Нет IOCTL/устройства/WMI: в work/dev/signed/elishbl-bl2.sys (sha1 a7e4951eb970) нет импортов IoCreateDevice, IoWMIRegistrationControl; есть ZwNotifyChangeKey, ExCreateCallback, PoRegisterPowerSettingCallback, MmMapIoSpaceEx. Железо: битбэнг KTZ8866@0x11 на TLMM 0x0F500000+60/61*0x1000 (:16,317-318), регистры 0x04 (биты 2:0) / 0x05 (10:3).
- [факт] KTZ8866 в DT на i2c@a8c000 (data/share/live.dts, sha1 bb6976775c4b, :33733,33864; :41727 «qupv3_se11_i2c»).
- [факт] Под BasicDisplay ползунка Windows не было: рабочий путь — ярлык brightness.ps1 (data/xe/elish-wifi/elishbl/brightness.ps1) пишет в реестр; свой KMDOD elishdod (data/share/src/elishdod/elish_bl.cxx:204-216, DXGK_BRIGHTNESS v1) дал код 43 (docs/memory/project-elish-mu-silicium.md:62). [гипотеза] отдельного артефакта «слайдер не появлялся» нет.

## 3. qcdx: как реализована яркость (p1m)
- [факт] DxgkDdiQueryInterface 0x295620 сравнивает GUID:
  - 0x2957b4 → FDE5BBA4-B3F9-46FB-BDAA-0728CE3100B4 (.rdata 0x194d00) → 0x269cf8, v1, size 0x38 (GetPossible/Set/Get = 0x268b70/0x268ff0/0x268ef0);
  - 0x2958b0 → 148A3C98-0ECD-465A-B634-B05F195F7739 (0x194d30) → 0x269a38, v2, size 0x58;
  - 0x295914 → 197A4A6E-0391-4322-96EA-C2760F881D3A (0x194db0) → 0x269ba0, v3, size 0x48.
  Имена GUID для v2/v3 — [гипотеза] (заголовков WDK нет).
- [факт, по дампу] интерфейс отдаётся только если ([[ctx+0x3bc0]+0x2c]&1) (v1/v2) или бит 7 (v3). Кто ставит этот бит — НЕ найдено.
- [факт] цепочка Set: 0x268ff0 → 0x2bee50 (уровень в [disp+0x251]) → 0x2bf340 → vtbl+0xd8. [гипотеза] она заканчивается в 0xe28f0: прямых bl нет, только запись указателя как param_3[7] в 0xe35b8 (дамп :147838).
- [факт p1m] 0xe28f0: переключатель по [0x220128+idx*0x1b18] — это BacklightType XML (0x1d95f8−0x1d95b0 = 0x48 = 0x220128−0x2200e0): 0→пропуск, 1→0xe3e10 (PMIC), 2→0xe4178, 3→0xe3f28, 5→0xef938, иначе код 3. XML K81: BacklightType=2, PmicControlType=2, BitWidth=11, Default=25 (data/xe/elish-gpu/panel/elish_k81_42_02_0a.xml sha1 ad7e313af639, :316-322). BacklightBitWidth в таблице тегов qcdx нет (work/tasks/display-scout-20261114/qcdx-panel-tags.txt sha1 7c3de3b83cb8) — не читается; Pmic*/Wled* для типа 2 не нужны.
- [факт p1m] тип 2, 0xe4178: берёт из списка ресурсов дисплея ([tbl+0x3f0+idx*0xa0], записи с +0xc==1, счётчик +0x78) запись с ненулевым хэндлом [x22]; только тогда bl 0xd49d0 (w1=3), разбор пакетов «u32 длина + байты» и для каждого bl 0xd46e0(handle, buf, 2) = I2C-запись (рег, знач) через callback ОС. Нет хэндла → return 0 без вызова BLCP.
- [гипотеза] «тип 3 в 0xd49d0 = ACPI-метод BLCP»: косвенно (float 0..1 → 0..0xFFFF, буфер 0x100, 2 аргумента; таблица имён _ROM/BLCP/PPCC… .text 0x148f08.., реестровый override Miniport\DISPLAY\Config).
- [факт, по дампу] тип 3, 0xe3f28: BLCP вызывается без условия, пакеты уходят в DSI (0xf3d30; байт 0xFF = задержка), при пустом ответе запасной DCS {0x15,0x51,level}.
- [факт p1m] уведомление: на 0xe2a50 условие по биту 23 слова [0x220fd0+idx*0x1b18] обходит весь блок; далее маска [tbl@0x1c6ec8+idx*4]&4 (0xe2b28-0xe2b34), ExNotifyCallback([tbl+0x98], &{4, idx, percent, значение}, 0) (0xe2b74). Объект \Callback\QCDXDL_BACKLIGHT_CHANGE (строка .text 0x147758) qcdx создаёт ExCreateCallback(Create=1, AllowMultiple=1, OBJ_PERMANENT). Маску включает обработчик \Callback\QCDXDL_EVT_REGISTER = 0xaa180 (p1m): Arg1→ULONG idx (1..11; 0 отвергается), Arg2→ULONG* маска, ORится в [tbl+idx*4]; нужен [tbl+(idx+0xb)*4]≠0 (дисплей зарегистрирован). Таблица имён/обработчиков — RVA 0x18fdc0. Смысл полей +8/+0xc структуры не установлен.

## 4. ACPI/DSDT
- [факт] методов яркости ACPI нет: _BCM/_BQC = 0 в live.aml; «_BCL»×8 — подстроки PM*_BCLBIG_* (live.dsl:862-869). BLCP в живом DSDT = заглушка Buffer(0x100) (work/tasks/display-scout-20261114/acpi/live.dsl sha1 0784c040e4db, :88810-88813); PBRT/PBRC/PPCC… пустые.
- [факт] у nabu (acpi/nabu.dsl sha1 ac589a6add73): BLCP (:83924-83962) строит пакеты {u32=2, рег, знач}: уровень 0 → {08,1F}; иначе {05, Arg0*0xFF/0xFFFF}, {08,5F}; в _CRS есть I2cSerialBusV2 `8E 19 00 01 00 01 02 00 00 01 06 00 80 1A 06 00 11 00 "\_SB.I2C1"` (400 кГц, адрес 0x11 — тот же KTZ8866) (:69140-69160), RESI «I2C_BACKLIGHT» (:69300,69409), в PCFG группа Connection Configuration с `<Display1I2C1Info>I2C_BACKLIGHT,1` (:82017-82030). «Яркость ✅ у nabu» — цитата драйвера 8150 из work/tasks/display-scout-20261114/prior-art/REPORT.md (sha1 404b466ef114), не наша проверка.
- [факт] у нас: нет Display1I2C1Info (0 вхождений в live.aml), нет I2C-ресурса; GPU0 в живом DSDT имеет только XCRS/XESI (live.dsl:67416+, _HID QCOM253A), настоящие _CRS/RESI даёт SSDT_ELSHGPU (data/xe/elish-gpu/next/step6/b3/SSDT_ELSHGPU.resi14.asl sha1 faf41eda87f8: I2C нет, комментарий про ERR 381 при несовпадении RESI/_CRS). Какой именно SSDT стоит в живом образе — не установлено. Контроллера для 0xA8C000: байтов 00 C0 A8 00 нет ни в live.aml, ни во всех SSDT_*.aml (есть только I2C5/I2C8/IC10 и SSDT_ELSHI2C).

## 5. Альтернативы
- (а) Свой WMI WmiMonitorBrightness в elishbl: [гипотеза] нужны IoCreateDevice + IoWMIRegistrationControl + MOF + имена экземпляров монитора, ~300-500 строк, риск дубля с интерфейсом qcdx; документацию MS сверить не удалось — не рекомендует.
- (б) KMDOD (elishdod) — провал, код 43.
- (в) Путь nabu (тип 2 штатно): XML-группа в 6 копий PCFG + I2cSerialBusV2 в _CRS и «I2C_BACKLIGHT» в RESI на одном индексе + новый ACPI-узел I2C для 0xA8C000 (PEP/TLMM) + BLCP через rename в DSDT; битбэнг elishbl конфликтует. Самый объёмный.
- (г) Тип 3 + ASL: правка одной цифры XML (длина та же) ×6 + rename BLCP→XLCP и новая BLCP в SSDT, битбэнг TLMM в ASL (прецедент OperationRegion — GCCG/GPCR в SSDT_ELSHGPU), возврат пакета {02 00 00 00, FF 00} против запасного DCS. Неизвестно: побочные эффекты типа 3 в других местах qcdx, гонка с elishbl на GPIO60/61.

## 6. Рекомендация — подписка elishbl на QCDXDL_BACKLIGHT_CHANGE (не трогает ACPI/XML/UEFI, картинка не рискует)
- **Шаг 0** (координатор, на живой загрузке с qcdx, без правок): есть ли ползунок в Windows и класс WmiMonitorBrightness (root\wmi). Если нет — три пути через qcdx не помогут; ищем писателя бита шлюза [[ctx+0x3bc0]+0x2c]. Скрипт проверки готов: work/tasks/nokd-20261115/bright-check.ps1 (только чтение).
- **Шаг 1** (elishbl-bl3, наш код, без подписи — подпись координатор): в DriverEntry ExCreateCallback(\Callback\QCDXDL_BACKLIGHT_CHANGE, Create=TRUE, AllowMultiple=TRUE, OBJ_PERMANENT как у qcdx) + ExRegisterCallback; обработчик только копирует 4 ULONG и KeSetEvent (как PsCb, elishbl.c:177); Worker логирует поля сырыми, затем применяет процент (через Ramp). Подписка на маску 4: ExCreateCallback(\Callback\QCDXDL_EVT_REGISTER, TRUE, TRUE) и ExNotifyCallback(obj, &idx, &mask=4); повторять каждые ~5 с, пока не придёт первое событие (qcdx стартует после gpu-arm и может перезагрузиться по TDR, обработчик до своей регистрации не принимает). id дисплея [гипотеза] 1; пробовать 1, затем 2.
- **Критерий:** ползунок двигается — в elishbl.log есть события с полями; яркость меняется.
- **Если событий нет:** запасной вариант исследователя — снять условие уведомления на 0xe2a50 в qcdx (правка драйвера, отдельным шагом); затем вариант (г); путь nabu (в) последним.

## 7. Не проверено
Кто ставит гейт [[ctx+0x3bc0]+0x2c]&1 и [disp+0x34]&1 (будет ли у Windows вообще интерфейс яркости); стр. 23375 дампа (поле +0x2c) — другая структура, не писатель гейта; кто ставит бит 23 в [0x220fd0+...]; смысл полей +8/+0xc события; реальный id дисплея; какой SSDT_ELSHGPU в живом образе; связка vtbl+0xd8 → 0xe28f0 и тип 3 = BLCP (косвенно); работоспособность WMI-архитектуры (документация не сверена).
