# A650 preemption / restore: независимый офлайн-разбор

Дата: 2026-11-13. Устройство, kd и SSH не использовались. Обычные shell-инструменты (llvm-objdump, Python pefile), не REA Evidence: REA MCP в сессии отсутствует.

Бинарник: `work/dev/signed/qcdxkm8250-s4a-p1h.sys`, проверенный SHA1 `cd39bb9415ccad9a3c6b1b0f4606404f97870905`. Адреса ниже RVA (база 0x140000000). Источник Android: `data/share/drv/linux-ref/xiaomi-elish-r-oss/drivers/gpu/msm/`.

## 1. CP_CHICKEN_DBG: версия про возврат 0x28801 из restore-list ослабла

Проверено непосредственно на p1h:

- `2b42a4: str wzr,[x8,#0x2104]` — запись нуля в CP_CHICKEN_DBG.
- Таблица RVA `19e440`, 37 пар register/value: CP_CHICKEN_DBG=0x841 во второй паре; on-disk value=0. Первая пара — GBIF_QOS=0x11.
- `2b442c–2b4440` читает по 37 адресам текущие значения MMIO (`ldr w8,[base,w9,uxtw #2]`) и записывает их в value-поля таблицы.
- `2b4454–2b4468` то же для 30 пар по RVA `1a8110`.
- `2b4488` buffer payload начинается с `[H+1510]+0x10`; первая таблица копируется через `2b44b8`, вторая через `2b44c4–2b44d0`. `list_offset=0x4a` dwords (37*2); static length=0x86 (67*2).

Таким образом, при последовательном выполнении и успешной записи p1h список должен сохранить НОЛЬ, а не старый литерал 0x28801. Статика не доказывает readback на железе и не исключает другие писатели.

В kgsl `adreno_a6xx.c:20–89` CP_CHICKEN_DBG именно в IFPC-only части, не в общей IFPC+preemption. Список тоже заполняется текущими значениями регистров (`a6xx_patch_pwrup_reglist:352–408`). Не стоит называть его общим context-switch restore без уточнения.

Оставшийся реальный diff: у qcdx отсутствуют A650-specific CP_PROTECT+47 и TPL1_BICUBIC[0..4] в двух проверенных static lists. Это совпадает с прежним TABLE.md. Runtime dynamic suffix не проверен; отсутствие во всём restore buffer не доказано. Эти различия потенциально важны после collapse/context restore, но не объясняют автоматически первый preemption timeout.

## 2. Найден конкретный аппаратный путь preempt (связь с DDI должен подтвердить координатор)

Функция `1cd10`, вход x0=H, w1=requested fence:

- `1cd54` пишет 3 в окно GMU `[H+18]+0x2ec58`, `1cd58` ставит `[H+1a8c]=1`.
- При `[H+1080] bit26=1` переходит в `1ced0`: fence page CPU VA=`[H+298]`, requested fence пишется в `+54`, затем `dmb sy`.
- Если `[H+1a88]!=0`, выбирает значение CP_CONTEXT_SWITCH_CNTL по `([H+1080]>>18)&0xff`: mode 0x1a → 0x361; 0x1b → 0x161; 0x10/default → 0x121.
- `1cf6c` пишет это значение в GPU MMIO `+0x2280` (=dword 0x8a0, CP_CONTEXT_SWITCH_CNTL).
- Если flags bit11=1, читает GMU `[H+18]+0x2ec4c`; пока bit1=1, повторяет запись. Это похоже на fenced write и WRITEDROPPED, согласуется с регистром AHB_FENCE_STATUS в kgsl.
- Если `[H+1a88]==0`, уходит в альтернативный callback-путь `1cf94`; не объявлять его бездействующим без дальнейшего разбора.
- При flags bit26=0 формирует отдельный пакетный submit (`1cd60–1cecc`).

Проверенный kgsl (`adreno_a6xx_preempt.c:244–415`): записывает TTBR/context-id в SMMU record, выставляет keepalive через AO_SPARE_CNTL|2, fenced writes restore addresses, **ждёт GMU ACTIVE после первой записи**, затем пишет CP_PREEMPT. Default control в `adreno.c:69–71`: level=1, skipsaverestore=1, usesgmem=1 → 0x341. qcdx mode0x1a=0x361 отличается дополнительным bit5; семантика bit5 НЕ установлена. Из одного различия нельзя выводить неверность qcdx.

Запись qcdx +2ec58=3 согласуется с AO_SPARE_CNTL, поэтому отсутствие keepalive НЕ утверждается. Ожидание ACTIVE внутри просмотренной функции не найдено; оно может быть выше по цепочке. В отчётах встречается flags=0x146bfe73 (bit26=1, mode=0x1a), но исходный ctx там неоднозначен — для выбора ветки нужно снять flags именно из H, переданного в 1cd10.

## 3. Различие YIELD видно даже в сохранённом runtime-логе

`E1az2-arm.log:5069–5072` и `5237–5240`:

```
... 70108003 005d0401 ... 00010008
706b0004 00000000 00000000 00000000 00000000
```

Т.е. CP_CONTEXT_SWITCH_YIELD с четырьмя нулями. На p1h генератор в `1d53c–1d59c` действительно кладёт этот заголовок и 4 нуля. Это не ошибка чтения последнего дампа.

kgsl `a6xx_preemption_post_ibsubmit:576–579` кладёт `{0,0,1,0}`. Третий payload отличается, но назначение пока не установлено. У A5xx комментарий на последний payload говорит interrupt-on-completion, и A5xx использует `{0,0,1,1}` (`adreno_a5xx_preempt.c:442–447`); **нельзя переносить семантику A5xx на A650 без подтверждения SQE**. Нулевой адрес означает, что третий dword может вообще не использоваться как write-data; сам diff не основание для патча.

Web corroboration только определения opcode/старого A5xx, не семантики A650: https://android.googlesource.com/kernel/msm.git/+/86d2b7f362c580a967155a78a448b17cc4519221/drivers/gpu/msm/adreno_pm4types.h . Дальнейшая интерпретация должна опираться на A650 SQE или точное описание пакета.

## 4. Следующее различающее наблюдение

После подтверждения, что preemption дошёл до активного GPU H, лучше всего одна точка на `1cd10` с H, requested fence, flags1080, 1a88/1a8c и fence-page+8/+54. Это отделяет ветку программного submit от аппаратного trigger и показывает, не выбран ли иной режим.

Затем установить: достигается ли запись `1cf6c`, возвращается ли функция, какой expected preemption fence ожидает scheduler и попадает ли соответствующее completion в ISR. На этом этапе смысл отсутствия обычного submit становится проверяемым — scheduler мог сначала ждать preemption.

Если нужны restore данные: CPU RAM `[H+1510]` с header и первыми двумя парами; значение CP_CHICKEN_DBG лежит в payload второй пары, `[H+1510]+0x1c`. Чтение RAM не требует MMIO. Это проверяет гипотезу восстановления старого значения напрямую. Не использовать adapter-context вместо H.

## Границы

Ответ на устройство не получен; точный callback mapping, hardware revision, полнота dynamic restore-list, значение CP_CNTL bit5 и смысл третьего YIELD dword остаются открыты. Исправления не предложены как готовые. Сильнейший отрицательный результат: статический список не содержит hardcoded 0x28801, а переснимает состояние после p1h.
