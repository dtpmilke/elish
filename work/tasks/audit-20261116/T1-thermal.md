# T1 — тепловая подсистема и датчики (аудит 2026-11-16)

Только чтение. Устройство не трогалось. Пути и строки — по grep/срезам.

## Итог
Прямого пути от тепловой подсистемы к таймауту HFI GX_BW_PERF_VOTE в собранных данных нет. [факт] elishtsens не пишет ни в GPU, ни в GMU, ни в RPMh. [г] Косвенный путь возможен только через внутреннюю логику LM/isense в qcdx или GMU, и её пока не проверили.

## Что есть в Android DT (live.dts)
1. [факт] Датчики GPU: gpuss-0-usr (tsens ch 0x0f, live.dts:778) и gpuss-1-usr (ch 0x08, :985). Оба user_space, без действий ядра; пороги passive 125 °C (0x1e848) и 115 °C (0x1c138).
2. [факт] gpuss-max-step (step_wise, live.dts:1008–1028): trip gpu-trip0 = 0x17318 = 95 °C, cooling-device = phandle 0x1c (kgsl-3d0, :38287, #cooling-cells :38271). То есть на Android троттлинг GPU по температуре делает kgsl, а не GMU.
3. [факт] kgsl-3d0 (live.dts:38254–38287) содержит isense_cntl 0x3d8b000 (:38258), qdss_gfx 0x6900000, isense_slope в nvmem. Это элементы LM/isense GPU.
4. [факт] В ACPI (display-scout acpi/live.dsl) есть набор TZ (\_SB.TZ1…TZ99, _PSV/_CRT). Ни одной зоны, привязанной к GPU0, не найдено; у GPU0 только ресурсы и _DEP.

## Что есть под Windows
- [факт] D-acpi-inf.md, п.12: isense_cntl, qdss_gfx и IRQ GMU 0x130/0x131 отсутствуют в _CRS. Есть в DT, нет в ACPI.
- [факт] REGR (regr-live.txt): DisableGmuACD=1, DisableICG=1, DisableGmuCG=1, PreventPowerCollapse=1, EnableFallbackToDisableSecureMode=1; DisableThermalMitigation=0, ForceMaxPerf=0. У vendor и nabu все эти ключи = 0. Ключа EnableIsense в REGR нет (значение по умолчанию драйвера не проверено).
- [факт] qcdxkm8250-s4a-p1r.unsigned.sys содержит строки: DisableThermalMitigation, DisableThermalDomain, THERMAL_DOMAINS, LimitForPassiveCooling, EnableIsense, IsenseColdTrim, LM_Long_History_FIFO_Handler, ResMgrReqClkThrot, RsccSetVoltageVoteData. Строк Tsens, LMH и Temperature нет. Строки HFI_* в основном видеокодека (VENC/DECODE) и к GMU не относятся.

## Наши тепловые правки (elishtsens, work/dev/thermal-ctl3/src/elishtsens.c:1–40, 76–89)
- [факт] Читает TSENS (SROT 0xC222000 и 0xC223000), пишет в Services\elishtsens\Readings. Опрос раз в 2 с, только чтение регистров TSENS.
- [факт] При ThermCtl=1 ограничивает CPU-домены EPSS (+0x320), раз в 1 с перезаписывает. Silver/Gold/Prime, без GPU. Маска big 0x7f80 исключает gpuss-0 (ch15, код строки 76–77).
- [факт] Пороги: Silver 85/95 °C (наши, в DT нет), Gold/Prime 75/95 °C, минимум при 110 °C, порог 115 °C. Ступеней для GPU нет.
- Ранжирование ниже.

## Ответы на вопросы
1. Зоны и датчики GPU: см. выше. Под Windows зоны GPU нет, датчики gpuss читаются только elishtsens.
2. Наши правки: тепловой блок трогает только CPU (EPSS). Guard и OneShot не влияют на GPU. Нерешённое: DisableGmuACD/ICG/GmuCG=1 — наше отключение энергетики GMU, потенциально значимо для GMU, но не тепловое.
3. Тепловая логика qcdx: [г] строки есть, но наличие строки ≠ вызов. Признаков температурного входа в HFI не найдено.
4. Журналы температуры GPU за 15–16.11 в работе не найдены (поиск по work/runs и docs). Последние данные: 2026-11-05 16:23 — gpuss-0 36.4 °C, gpuss-1 38.6 °C, CPU 39.5–42.6 °C в простое (docs/CHECKPOINT.md:178). Под нагрузкой GPU температур в записях нет. Параметры Readings для следующей загрузки уже в CPU-HANDOFF.md:11.

## Ранжированные проверки
1. [высокий] Дизассемблировать qcdx: найти xref строк EnableIsense, LM_Long_History_FIFO_Handler и DisableThermalMitigation. Проверить, отправляет ли какой-либо путь HFI-сообщение LM/ISENSE/ACD до первого 497. Критерий: есть ли путь от этих строк к отправке HFI до 497. Исполнитель — arm64-reviewer.
2. [средний] Проверить, пишет ли qcdx в isense_cntl (0x3d8b000 из DT) при EnableIsense по умолчанию, и откуда берётся этот адрес, учитывая отсутствие в _CRS. Критерий: есть ли запись в 0x3d8b000 до отказа.
3. [низкий для HFI, нужен для статуса] Тепловая запись: на следующей загрузке под нагрузкой снять Readings gpuss-0/gpuss-1 и ThermTmax вместе с 497-событиями. Критерий: температура GPU в момент 497 (если >95 °C — гипотеза тепловая, иначе отбрасываем).

## Вывод
Тепловая подсистема не является очевидной причиной отказа GMU. Наши тепловые правки не касаются GPU. Единственный пункт, который стоит проверить на связь с GMU, — отключённые DisableGmuACD/ICG/GmuCG и неизвестное значение EnableIsense.
