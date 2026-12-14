# Existing DTCM capture в точном p1x

**READY, но только узкий пассивный host-capture уже прочитанного breadcrumb при boot-timeout77c. NOT READY для полного exception record и для DTCM-съёма на HFI497.** Новый MMIO-read, новый buffer и патч не нужны для готовой узкой точки. Нынешний EARLY1 не следует расширять поспешно: он отвечает на первый HFI497;77c — отдельный boot-failure вопрос.

Устройство/KD/драйвер не затрагивались. Основа: точный p1x unsigned SHA256 `9a261773186e662603fb1478be184de0dee5418571c00edf02a55b2f9a6020ce`. Скрипт `existing_dtcm_scout.py`, сырой вывод `existing-dtcm-raw.txt`. Сохранённые L0 отдельно проверены `check_saved_dtcm.py`, результаты `saved-dtcm-rows.json/txt`.

## 1. Штатный read найден, сходимость адреса доказана

GMU start2bc680 принимаетH вx0 и сохраняетx20=H@2bc69c. Он опрашивает FW_INIT_RESULT через `[H+18]+1e070` @2bca60; последний результат находится вcaller stacksp+10.

После исчерпания poll проверяется `[H+1198]`. Для family57/71 выполняется:

```text
2bcac4 ldr x8,[x20,#18]           ; host MMIO base из H
2bcac8 add x8,x8,#14,lsl#12
2bcacc ldr w9,[x8,#fdc]          ; существующее чтение HmappedGMU+14fdc
2bcad0 str w9,[sp,#14]           ; обычная kernel stack копия
2bcad4 ldp w1,w2,[sp,#10]        ; w1=последний FW_INIT_RESULT, w2=breadcrumb
...
2bcaec mov w0,#77c
2bcaf0 bl 10920                  ; return LR=2bcaf4
2bcaf4 b 2bc9ac
```

Windows offset14fdc в точности совпадает с независимым KGSL mapping: DTCM_START1c400(word units)→host offset11000, плюсDTCM breadcrumb offset3fdc. Firmware VA10007fdc. Значение не выводится из чужого cached pointer: driver уже сделал этот read для данногоH и данного вызова.

Для прочих families выполняется logger783 с FW_INIT_RESULT без DTCM-аргумента. Не применять ABI77c к783.

## 2. Готовая пассивная точка и lifetime

Только **на входе PC=qcdx+10920 до первой инструкции**, с одновременно проверенными:

- w0=77c;
- LR=qcdx+2bcaf4;
- x20=текущийH и совпадение family57/71 по ordinary host memory;
- driver hash/module base соответствуют точному p1x.

Тогда w1 — последний FW_INIT_RESULT, w2 — существующий DTCM breadcrumb. `[sp+10]` и `[sp+14]` — те же два DWORD внутри ещё живогоframe2bc680 (локальная часть120 байт плюс сохранённые регистры); можно сверить сregister arguments, не перечитывая MMIO.

Вход10920 начинается `stp x29,x30,[sp,#-10]!`. Если точка поставлена после этой инструкции, SP уже другой; нельзя копировать указанные offsets без коррекции. Поэтому точныйPC важен. После возврата/размотки stack lifetime заканчивается; сохранить bytes/regs нужно доresume. x20 держит H доэпилога2bd0e8, затем исходныйx20 восстанавливается.

Ветка2bcaf4→2bc9ac выставляетfailurew19=0 и идёт к2bd0d4, где возвращаетw0 и разматываетframe. Между штатным read2bcacc иloggerentry77c нет вызова NMI/reset/cleanup. Но **это не доказывает, что до текущего start не было прошлого recovery/NMI**. Snapshot должен содержать current boot/session, точный caller stack, family/state и порядковый номер наблюдаемого вызова; старый breadcrumb может отражать прежний fault эпохи.

H+1970 не следует называть однозначной generation именно2bc680: просмотренные accesses показывают increment в другом пути21e28/22014–22028, а не на входеGMUstart. Его можно сохранять как сырое поле, но отождествление с каждым boot attempt не доказано. Доидентификации корректногоgeneration наблюдатель обязан сообщать «первый77c, наблюдённый в этой KD boot-session», а не «первый fault за жизнь GMU».

## 3. Данные уже могут попасть в обычный L0

10920 — wrapper: берёт original LR и передаёт level0, code и аргументы в107d8. Core logger107d8 выбирает обычное host-memory кольцо; при включённой записи и валидной capacity пишет record40 байт:

| Offset вrecord | Содержимое |
|---|---|
| 00 | timestamp64 |
| 08 | общий logger sequence |
| 0c | low32 return-callsite |
| 10 | original w1 — FW_INIT_RESULT для77c |
| 14 | original w2 — DTCM breadcrumb для77c |
| 18..20 | следующие3args |
| 24 | code77c |

Это подтверждено107d8/108ec..10900 и перестановкой аргументов10928..10950. На входе logger исходный77c ещё не записан; готовый record появляется только после продолжения и commit. Свидетельство в retained L0 нужно проверять по code **и** low32 LR, согласованному с modulebase+2bcaf4. Одного случайного числа77c в blob недостаточно.

L0 — кольцо, запись фильтруется по level/mask и может перезаписываться. Наличие свежего77c record даёт обычную host copy без MMIO; отсутствие не исключает событие за retained window или при выключенном logger.

## 4. Проверка уже сохранённых RET1/FWT4 данных

Проверены по256 записей40 байт (полный размер2800) в каждом:

| L0 файл | SHA256 |77c/783/2012/202d вrecord-code |
|---|---|---|
| ret1-20261118-ring-hfi-l0.bin |573f81537345bc91ce181c13ec286f0b79fde8cad47b6adeaa97a0990e19dab6 |0 |
| fwt4a-20261118-ring-hfi-l0.bin |b7dd7c3ce01fc7263ee192bed2c32176e3ae137d2edfacef5de0757aba8be9f2 |0 |
| fwt4b-post-20261118-ring-hfi-l0.bin |659ebbc9fce42eeae641c7c1f6a271207f953dcdc96381a09512969e638100ef |0 |

Найдены497: RET1 хранит seq34–37; FWT4B-post —seqf4 и136–138. Следовательно, в **этих конкретных retained L0** DTCM breadcrumb77c не сохранён; восстанавливать его из HFI497 args нельзя. Это отсутствие в ограниченном окне, не доказательство отсутствия boot failure вне окна.

FWT3c L0 также просмотрен, совпадений целевых кодов нет. Новая загрузка ради анализа уже имеющихся blobs не требуется. Если EARLY1 даст497 без77c, это HFI отказ, а не основание перетрактовать его в CM3 boot fault.

## 5. Что не найдено и ограничения поиска

Искомый full fault record100054a0→host offset124a0 пока **не найден как готовая обычная host copy**. По всем исполняемым секциям точного p1x проверены прямые immediates3fdc/14fdc/124a0/10007fdc/100054a0/54a0/14a0 и mem operands сfdc/3fdc/4a0; релевантный прямой breadcrumb read —2bcacc. Это не полное доказательство отсутствия generic range-dump, computed address или indirect copy. Полный dataflow generic diagnostic list не выполнялся в ограниченном scope.

HFI497 path2bec20..2bec5c содержит счётчик, seq из request и logger; он не читает DTCM record/breadcrumb и не передаёт его в497 args. Текущее чтение только host H/очередей в EARLY1 это не меняет.

Cooperative reset2b6808 имеет собственные hardware writes: WDOG disable, doorbell20000, затем при условиях NMI bit200 в CM3_CFG и SYSRESET1. Его последующие данные нельзя объявлять пассивным состоянием до reset. Не вызывать этот путь ради fault snapshot.

## Следующий информативный шаг

Сейчас продолжать EARLY1 как запланировано: earliest HFI497 before cleanup, без нового MMIO или изменений драйвера. По его артефактам сначала определить, событие — HFI или ранний CM3 boot failure. Если отдельно воспроизводится77c, уже известна пригодная resident logger точка для пассивного arguments/stack capture; потребуется отдельно проверенный observer с nonce/session/caller proof, недолгая остановка и автоматический archive/resume. Это **READY метод наблюдения существующей host copy**, но готовый пресет в этой задаче не собирался и не запускался.

Для вопроса «lost IRQ против stopped CM3» полное решение остаётся NOT READY: положительный77c с fault breadcrumb сузит boot failure, однако отсутствующий77c, статичный breadcrumb или успешный boot не являются признаком непрерывного исполнения CM3. Full record copy/lifetime/generation и пассивный sleep/fault gate должны быть отдельно доказаны, если EARLY1 указывает именно на HFI после успешного старта.
