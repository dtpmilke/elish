# Явная дополнительная страница GMU log allocation — офлайн-скаут

**NOT READY как одна узкая правка для следующего прогона.** Идея технически имеет существенно лучшее владение памятью, чем запись в неизвестный хвост firmware reserve: текущий qcdx действительно имеет size-driven reserve/backing/map/free путь. Но в p1x allocated size и advertised log ring size связаны одним полем. Одного изменения 0x4000→0x5000 недостаточно: оно расширит и ring, который тогда сможет перезаписать диагностическую страницу. Разделение требует отдельного нового дизайна и проверки как минимум allocation size, ring config, и инициализации/доставки адреса. Текущий B journal этим отчётом не меняется.

Никакие firmware/driver не изменялись и не собирались; устройства/KD/подписи не было. Исследование — точный p1x unsigned SHA256 `9a261773186e662603fb1478be184de0dee5418571c00edf02a55b2f9a6020ce`, Capstone/pefile, плюс сохранённый FWT4A H. Скрипт `explicit_storage_scout.py`; сырой листинг `explicit-storage-raw.txt`. Имена функций ниже описательные, не восстановленные symbols.

## 1. Истинный allocator установлен через сохранённые pointers

FWT4A PC `fffff8028670ec38` = qcdx+2bec38, значит base=`fffff80286450000`. В сохранённом H:

| Поле | Pointer | RVA/значение |
|---|---|---|
| H+228 | `fffff802866ba170` | qcdx26a170 allocate wrapper |
| H+230 | `fffff802866ba220` | qcdx26a220 free wrapper |
| H+1568 | `ffffa00ad86cb720` | domain handle |
| H+1a48 | `ffffd480c489d000` | host log VA |
| H+1a78 | `60001000` | GMU log VA |

Это собственный qcdx путь, не предположительно совпавший слот DXGKCB. `26a170` валидирует context через5350, затем вызывает279358 с descriptor;26a220 аналогично вызывает2796f0. HandleH1568 присваивается по найденному имени `GmuInternal` (literalRVA343040, match2b4c80→store2b4c98). Отдельное имя `GmuCached`RVA343030 попадает в другие поляH1558/H1560. Реальные объекты domain и их vtables не были сохранены в H blob, лишь их pointers.

## 2. Descriptor и allocation: что доказано

Инициализатор2bc520:

| Offset от H1a40 | Инициализация | Роль по использованию |
|---|---|---|
| +0 | DWORD4000,2bc574/57c | запрашиваемый byte size |
| +4 | DWORDc,2bc560/564 | alignment parameter, передаётся allocator |
| +8 | output | CPU VA, читаетсяH1a48 |
| +10 | DWORD1,2bc570/578 | количество domain entries |
| +18 | pointerH1a68 | array descriptor |
| +20 | outputH1a60 | owned backing/mapping object |
| entry+0 | handleH1568 | `GmuInternal` domain |
| entry+8 | DWORD3,H1a70 | domain flags |
| entry+10 | outputH1a78 | GMU virtual address |

Callback26a170→279358:

- Descriptor size считывается в27938c/2793e4/279408, alignment в279458. Один entry для log.
- 279440..45c вызывает2aadf8 с domain, **полным size**, alignment, flags и указателем result-object. 2aadf8 вызывает domain-allocator vtable+70 (`2aaee0/2aaee4/2aaef0`), передавая size и alignment; сохраняет полученный0x40-byte allocation object.
- `ceil(size/4096)` вычисляется2793f0/27946c и передаётся2ab318. Эта функция проверяет pagecount против allocation-object size (`2ab3bc..3ec`), при необходимости выделяет backing `MmAllocatePagesForMdlEx` (`2ab498..49c`, bytes=pagecount<<12), затем передаёт MDL и allocation object в domain mapper vtable+98 (`2ab514..52c`).
- CPU alias получает2ab918 через `MmMapLockedPagesSpecifyCache` IATRVA14a340. Call2ab99c имеет CacheType=2 (в локальном WDK это MmWriteCombined), сохраняет mapped CPU VA в allocation object+18, затем2794f4 пишет её в descriptor+8.
- 2ab8c0 возвращает allocation object's VA(+8)/size(+10);27958c..590 сохраняет VA в entry+10 = H1a78.

Следовательно, увеличение запрашиваемого размера до5000 **должно пройти штатную проверяемую size-driven цепь** reserve→5-page backing→map→CPU alias, если domain allocator это поддержит. Это не просто запись за пределами имеющегося4000 allocation. Но фактическая domain vtable+70 реализация (выбор/выравнивание свободной GMU VA, проверки пересечений/limits) в этом скауте не установлена. Недопустимо обещать конкретное новое размещение только по наружному ABI.

## 3. Порядок и размещение HFI

Начало GMU2bc680 вызывает log initializer2bc520 в2bc7d4 и лишь затем HFI initializer2be180 в2bc7e4. В сохранённом FWT4A log имеет GMU base60001000, Q0 data600050b0, Q1data600060b0, Q2data600070b0. Текущее разнесение согласуется с размещением HFI после4000 log, но **не доказывает** bump allocator как единственный алгоритм.

При корректном reserve полного5000 диапазона другой allocation обязан быть размещён без перекрытия либо отказать; это ожидаемый контракт, а не доказанная внутренняя реализация callback+70. Нельзя просто записать counter по текущему60005000: в текущем4000-дизайне там HFI allocation. Новый кандидат обязан на живом startup подтвердить новый полный диапазон, обновлённые Q headers/data и отсутствие overlap прежде, чем исполнять диагностический store. Этот отчёт не даёт разрешения на новый аппаратный запуск.

## 4. RingSize пока связан с AllocatedSize

RVA2bc61c читает тот жеH1a40 size, затем:

```
config = (GMUbase & 0xfffff000) | (((size >>12)-1)&0xff)
```

Config сохраняется вH1a80 и2bc644 программирует GMU+1e400. Для5000 firmware получит5000 ring, если оставить код неизменным. Отдельного поля ringSize в этом initializer нет.

Поэтому минимум потребовались бы два независимых изменения данных/инструкций: запрашивать5000 backing и отдельно оставить firmware ring config4000. Здесь они только указаны как места зависимости, **готового patch-рецепта/байтов нет**. Временное восстановлениеH1a40 обратно4000 после allocation может сделать descriptor inconsistent для size-aware consumers и не предлагается.

H1a40 также копируется в диагностическую регистрационную запись (`2bc5d0..5dc`, вызов2b3e90). 2b3e90 **не выполняет SMMU mapping**: оно копирует0x40-byte diagnostic descriptor в списокH1b20 под mutex. Значит, при5000 размер diagnostic copy/dump тоже изменится; counter tail может попасть в него. Полный набор потребителей этого списка за пределами рассмотренных функций ещё не проверен.

Firmware logger получает ring capacity через programmed config/setup; менять его внутренние metadata вручную отдельно от этого startup не предлагается. До доказательства setup расчёта и пределов нельзя считать последний4K page исключённым из ring.

## 5. Lifetime и free

2bd1f4 сначала удаляет diagnostic list entry через2b3f78 по host VA, затем вызываетfree callbackH230 с тем жеdescriptorH1a40.

2796f0 использует retained allocation objectdescriptor+20: для каждого entry по flags вызывает2ab740 (unmap/backing освобождение), затем2ab1e8 (domain VA release). Очищает entry+10 и descriptor+8/+20. Размер free не перепридумывается как4000. В2ab740 backingMDL освобождается `MmFreePagesFromMdl` + `ExFreePoolWithTag`, CPU alias снимается `MmUnmapLockedPages`; release далее делегируется domain-vtable.

Это поддерживает архитектуру увеличенного единого allocation без самостоятельного lifetime tail page. Но без проверки domain reserve/release implementation и failure cleanup нельзя принять готовое разделение allocation/ring.

## 6. Что остаётся кроме размера

- **Детерминированная инициализация.** Новая диагностическая страница пока никем не инициализируется как counter с schema/version/generation. Даже если allocator возвращает нули в обычном случае, это не доказательство init/reset semantics при повторном GMU start. Нужен определённый init path, не ещё одно неподтверждённое предположение.
- **Доставка адреса.** Нельзя хардкодить60005000. Теоретически firmware уже имеет ringbase в descriptor10004110+4, и observer мог бы использовать base+4000; связь этого descriptor со вновь allocated tail и его lifetime нужно отдельно проверить. Host считал бы CPU baseH1a48+4000 только после подтверждённого5000 backing.
- **Видимость и ordering.** GMU domain `GmuInternal` и ранее подтверждённый ring transport лучше cached-code reserve; CPU alias здесь WC, а не объявленный MmNonCached. Нужны реальные mapping attrs domain и корректное publication ordering. Отсутствие MMIO timer/PendSV/logger не делает любую новую counter реализацию автоматически прозрачной.
- **Безопасное чтение.** Снимать tail page по старому4000 allocation запрещено: сейчас это OOB. Читать можно только для кандидата с доказанным5000 size и отдельным capture gate.

## Вывод

Установлен штатный allocator, способный получать больший size через собственные callbacks qcdx; free следует retained object. Это перспективный путь явного владения. Но **одной замены размера недостаточно**, кольцо тоже расширится и затрёт tail; отдельный size split, VA-allocator проверка, init/address transfer и capture gates ещё не сделаны. Поэтому скаут не предлагает этот вариант как одну узкую следующую правку и не выдаёт его за готовый replacement текущему B journal. Следующее полезное офлайн-доказательство, если к этому вернуться: установить domain vtable+70/+98/release targets и проследить programmed config→firmware ring capacity; затем проектировать отдельную контролируемую пару allocatedSize5000/ringSize4000.
