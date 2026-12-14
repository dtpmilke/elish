# Решения по GPU-таймауту

## 05.12.2026 14:10 +04:00 — triple-run дал fault-shaped IB/QDI окна

В `kd-dwm-qdi-20261205b` выполнена серия `single → alternate → single`; все
три процесса Qualcomm D3D9On12 прошли по 60 Present. На окне `alternate-2`
preempt RAM показал `3285/3286/3287` (completed/started/submitted), а ring
перед первым IB — `GPU VA=0x290012a000`, `975 DWORD`, с явным
`WAIT_REG_MEM(0x2a1fd)` перед ним. Второе окно показало
`4846/4847/4848`, `CP_SMMU_TABLE_UPDATE root=0x1dc502000/context=0` и
первый IB `GPU VA=0x2906f60000`, `965 DWORD`, без явного TLB wait. QDI ring
снят полностью. Это полезные fault-shaped окна, но прямой `540` из 596-МБ ETL
ещё не извлечён; cache/TLB и драйвер не менять до точной ETW-привязки.
Rollback чистый: SSH доступен, KD-wrapper остановлен, baseline DWORD/hash и
`boot_b` без изменений.

## 05.12.2026 13:50 +04:00 — root-update и первый DWM IB связаны live

Контрольный ordinary-Windows прогон `kd-dwm-ib-smmu-20261205a` выполнил 60
измеренных Present без `540`. В preempt ring найден завершённый пакет:
`CP_SMMU_TABLE_UPDATE` на index `8032` с `encoded_root=0x1ee521000` и
`context_id=0`, затем `CP_INDIRECT_BUFFER` на index `8072`,
`GPU VA=0x2900320000`, длина `975 DWORD`. Явного TLB wait перед IB нет;
CP/fence observer также сработал. Последовательность root-update → IB в
здоровом окне валидна, поэтому cache/TLB пока не считаются причиной 540 и
изменения драйвера/registry запрещены до захвата именно faulting окна.
Сырые данные: `kd-dwm-ib-smmu-20261205a` и
`context-control-measure-79328d9c056f42019ac991a26471133c`.

## 05.12.2026 13:30 +04:00 — qcdx StartDevice и page-table подтверждены рано

Ранний boot-time capture поймал callback `qcdxkm8250+0x3422c0` при базе
`fffff801`a8800000. Wrapper читает live global `qcdx+0x1e6fc8`, значение
разрешается в `qcdx+0x2934b0` — восстановленный `DxgkDdiStartDevice`.
На входе Dpi `x0` является callback table, поэтому adapter context нужно
брать из `x1`; для `x1=ffffcd86`51bc4000` поля дали
`+0x4148=ffffcd86`51aac010` и `+0x4150=ffffcd86`51b9a010`. Оба PT-объекта
созданы и ссылаются на общий backing/root `ffffcd86`524fc5e0`.
Регистрация qcdx и page-table init больше не являются блокером. Следующий
срез должен сопоставить root с конкретным DWM IB и `CP_SMMU_TABLE_UPDATE`
непосредственно до `540`; cache/TLB менять пока запрещено.

## 05.12.2026 13:08 +04:00 — Dpi StartDevice привёл к BasicRender

Точный абсолютный hook на `dxgkrnl!DpiDxgkDdiStartDevice` показал, что
внутренний callback берётся из `[x0+0x98]`; в одном пойманном вызове значение
разрешилось в `BasicRender!DlpStartDevice` (`fffff801`7d81e110). Точки на
статически восстановленные `qcdxkm8250+0x2934b0`, `+0x29ba78` и `+0x29b168`
не сработали. Это объясняет отсутствие PT-маркеров именно в этом callback
и не доказывает отсутствие более раннего qcdx StartDevice: post-boot
проверка показала `QCDX/qcsmmu Running`, Qualcomm PnP `OK`, `oem23.inf`.
Это также не доказывает проблему в cache/TLB или теле IB. Все breakpoint-и
сняты, KD выключен, baseline настройки и хеши сохранены. Следующий
эксперимент — ранняя диагностика регистрации qcdx и всех Dpi callback-ов.

## 05.12.2026 — точка virtual-submit (уточнено live-захватом)

Статически подтверждено, что `FUN_14003ca00` (`qcdx+0x3ca00`) — ветка `VedSubmitCommandsVirtual`; при создании внутренней таблицы callback она записывается в слот `param_3[3]`. Контрольный live-захват с `540=1` не вызвал `0x3ca00`, соседние `0x3c350/0x3fbe0` или вероятный `qcdx+0x150e0`. Поэтому эту статическую таблицу больше нельзя считать доказанным top-level DXGK dispatch для текущего D3D9On12 пути.

Следующий live-захват откладывается до offline-восстановления фактического `DXGKDDI_INTERFACE` из `StartDevice`; ставить новые breakpoints по предположению запрещено.

До получения SMMU `FSR/FAR` и аргументов этого callback запрещено считать причиной любой из cache-патчей. `p2k-renderkm` остаётся только офлайн-кандидатом и не применяется.

## 05.12.2026 — фактический top-level SubmitCommandVirtual пойман

Offline-карта `StartDevice` подтвердилась live: слот `DXGKDDI_SUBMITCOMMANDVIRTUAL` у текущего `p2j` ведёт на `qcdxkm8250+0x29fcb0` (база `fffff803`84360000). На контролируемом D3D9On12/DWM-прогоне первый видимый submit имел GPU VA `0x00000029`00180000, размер `0x1d8`, private data `0xac` с заголовком `ccaabbee`, fence `0x2012`, engine/node `0/0`. Перед `540` видны fences `0x2012..0x2015`; ETW сообщает `540` для completed `8215`, а следующий `8216` не попал в окно захвата. Это устанавливает реальный путь submit и границу первого потерянного IB, но ещё не доказывает, что причина — cache/TLB.

`RenderKm` и `Present` также наблюдались; `Present` вызвался до серии virtual-submit. Второй прогон был остановлен breakpoint-командой и не годится для оценки стабильности. Все breakpoints очищены, KD/BCD возвращены в обычный режим, `boot_b` не изменялся.

## 05.12.2026 — callback и внутренний сборщик IB подтверждены

Live callback `qcdxkm8250+0x2ad0f0` получил context/fence/flags/DWORD count/GPU VA/private-data pointer. Внутренний function pointer из `[context+8]+0x1220` разрешился в `qcdxkm8250+0x1bfe0` (`FUN_14001bfe0`), который вызывает `FUN_14001dd60` (`+0x1dd60`) с GPU VA и длиной IB и пишет `CP_INDIRECT_BUFFER` в CPU-mapped ring. Это правильная точка для дальнейшей привязки, но не доказательство причины 540 и не получение тела IB.

Breakpoint-прогон `kd-vsubmit-callback-20261205b` не использовать для stability-метрики: удержание callback вызвало timeout контрольного цикла. После него подтверждены обычная Windows, `KERNEL_DEBUGGER_ENABLED=False`, `KERNEL_DEBUGGER_NOT_PRESENT=True`, `EnableSystemCache=1`, `FlushTLBOnEverySubmit=1`, исходные `p2j/qcsmmu`; `boot_b` не трогался. Ни один драйверный/cache/TLB фикс не применён.

## 05.12.2026 12:18 +04:00 — descriptor подтверждён, page-table hook отложен

Прогон `kd-ib-map-builder-20261205c` подтвердил внутренний builder `qcdxkm8250+0x1dd60`: для свежего DWM submit он получил GPU VA `0x2900230000` и `0x162` DWORD, после чего формирует `CP_INDIRECT_BUFFER`; повторная подача того же VA с длиной `0xa` также наблюдалась. Hook allocation `qcdxkm8250+0x3a7d0` не дал match, а `engine+0x78c0` не дал SMMU root.

Офлайн-статикой уточнено, что `FUN_14029b168` записывает владельцев таблиц в adapter `+0x4148` (`GraphicsGlobalPT`) и `+0x4150` (`GraphicsPerProcessPT`). Ранний прогон `kd-pt-create-20261205d` показал методическую ошибку: deferred `bu` был поставлен до загрузки `qcdxkm8250`, а после `.reload` создание таблиц уже закончилось; валидных root-данных этот прогон не дал. Следующий эксперимент допустим только через `sxe ld:qcdxkm8250` и затем адресный hook на `+0x29b168`.

Оба прогона завершены rollback-ом: debug BCD/KD выключены, обычная Windows подтверждена, `EnableSystemCache=1`, `GraphicsFlushTlb=1`, `SmmuPtCaching=1`, исходные хеши `p2j/qcsmmu`, `boot_b` не трогался. Фикс драйвера не применялся.

## 05.12.2026 12:27 +04:00 — закрыт runtime-hook page-table init

В `kd-qcdx-load-20261205e` использованы `sxe ld:qcdxkm8250.sys` и затем абсолютные точки для текущей базы `fffff802`88340000: `+0x29b168` и `+0x174f0`. После загрузки модуля `FUN_14029b168` больше не вызывалась, поэтому root pointers не получены. Решение: не расширять live-DWM перехваты; следующий технический путь — ранний захват `StartDevice`/driver initialization с готовой картой базы.

Прогон завершён чисто: `KERNEL_DEBUGGER_ENABLED=False`, `KERNEL_DEBUGGER_NOT_PRESENT=True`, `EnableSystemCache=1`, `GraphicsFlushTlb=1`, `SmmuPtCaching=1`, хеши `p2j/qcsmmu` совпали; `boot_b` не трогался и драйвер не менялся.

## 05.12.2026 12:36 +04:00 — deferred module-qualified hook не сработал

В `kd-pt-deferred-sys-20261205f` повторён ранний захват с `bu qcdxkm8250.sys+0x29b168` и `bu qcdxkm8250.sys+0x174f0`. WinDbg оставил обе точки pending с предупреждением о неразрешённом символе; маркеры создания/активации PT отсутствуют. Это не evidence о содержимом page-table и не повод менять драйвер.

Прогон откатан: обычная Windows подтверждена, `KERNEL_DEBUGGER_ENABLED=False`, `KERNEL_DEBUGGER_NOT_PRESENT=True`, `EnableSystemCache=1`, `GraphicsFlushTlb=1`, `SmmuPtCaching=1`, исходные хеши `p2j/qcsmmu`; `boot_b` не трогался.

## 05.12.2026 — offline-карта DRIVER_INITIALIZATION_DATA завершена

Сопоставление локальной таблицы `DRIVER_INITIALIZATION_DATA` с порядком Microsoft подтверждает: `local_5e0 = FUN_1402934b0` (индекс 2, `DxgkDdiStartDevice`), `local_320 = FUN_14029fcb0` (индекс 90, `DxgkDdiSubmitCommandVirtual`). Внутри `FUN_1402934b0` вызов `FUN_14029ba78` идёт после `FUN_14029a680/29a488`; `FUN_14029ba78` вызывает `FUN_14029b168`, который записывает `GraphicsGlobalPT` в `adapter+0x4148` и `GraphicsPerProcessPT` в `adapter+0x4150`.

Следующий live-захват, если понадобится, должен целиться в `qcdxkm8250+0x2934b0`/`+0x29ba78` после подтверждённой базы модуля. Unresolved deferred `bu` больше не считать захватом. Подробная карта: `DXGK-TABLE.md`.

## 05.12.2026 14:46 +04:00 — targeted SAVE повторён, IB привязан до границы

В `kd-dwm-save-20261205e` тройной контрольный прогон завершился без зависания:
`single-1`, `alternate-2`, `single-3` — по 60 аппаратных `Present`. Preempt-снимок
поймал `completed=2976`, `started=2977`, `submitted=2978`; первый DWM
`CP_INDIRECT_BUFFER` имеет GPU VA `0x2902580000` и `975 DWORD = 3900 Б`.
Перед ним виден `WAIT_REG_MEM` (`0x2a1fd`), но `CP_SMMU_TABLE_UPDATE` в этом
окне нет; pseudo id1 указывает на `0x80004da000`.

SAVE hold сработал и полный `qdi-ring.bin` записан, но в кольце этого boot не
оказалось ни одной валидной QDI-записи subtype 1/3 для token `2977`:
`bind_first_ib_qdi.py` закономерно остановился на `Expected one QDI context`.
Поэтому тело 975-DWORD IB и активная PM4-команда всё ещё не доказаны; сырые
артефакты сохранены для следующего узкого перехвата. Диагностический срез
подтвердил device `ffff9a8702d0d000` и queue `ffff9a8701bff370`.

Rollback завершён: KD wrapper остановлен, одноразовый debug BCD потреблён,
обычная Windows снова доступна по SSH, `EnableSystemCache=1`,
`GraphicsFlushTlb=1`, `SmmuPtCaching=1`, исходные хэши `p2j/qcsmmu` совпали;
`boot_b` не трогался. Изменён только локальный SAVE-наблюдатель: чтение
`status.json` теперь терпит короткую атомарную замену файла.

## 05.12.2026 15:13 +04:00 — builder hook получил связку, затем debug target завис

В `kd-dwm-builder-20261205f` hook на `qcdxkm8250+0x1dd60` получил рабочую
пару `C=ffff99856ac28d30`, `GPU VA=0x2900230000`, `length=0x162` и CPU
ring-slot `ffffbb80e5a30c50`. Hook на `+0x1ca98` не сработал. После начала
`alternate-2` target перестал отвечать: KD break не подтверждается, SSH/ADB/
fastboot недоступны. Прогон не считать stability-метрикой и не считать BSOD.
Raw log сохранён; требуется физический reset, затем обычный временный
`fastboot boot`, без `boot_b`.

## 05.12.2026 — USB-only SSH recovery completed

SSH access was restored without a keyboard or Windows-side credentials. The
first apparent sshd_config/authorized-key records were short-name NTFS
aliases; writing their resident data without the 512-byte MFT USA tails made
one record BAAD. It was repaired offline by restoring FILE, the USA tails,
and the replacement bytes. The real long-name config was then updated safely
with USA-aware whole-record writes, and the key was placed in an existing
long-name file. Readback matched the public key. One normal temporary
fastboot boot followed; SSH authentication and the read-only GPU phase-1
readback passed. boot_b, GPT, QCDX, SMMU, BCD and live KD were not changed.

## 05.12.2026 — NFSU workaround validated

The current WER 141 entries were confirmed to be repeated reports of the same
2026-12-03 dump, not fresh failures. Native NFSU was then launched once and
reproduced d3d9on12.dll+0x5e518 without a new TDR. A reversible, game-only
dgVoodoo2 wrapper using OutputAPI=d3d11warp was applied via SCP/SSH. NFSU
survived the 60-second control interval with no new 540, Display recovery,
or d3d9on12.dll exception. No QCDX/SMMU/registry/boot change was made.
