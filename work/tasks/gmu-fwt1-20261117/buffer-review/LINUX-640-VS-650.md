# Mainline Linux DRM/MSM: A640 и A650 рядом

**Главный вывод: в проверенном mainline оба A640 и A650 идут через nonlegacy GMU/HFI. Нельзя строить матрицу как «A640=HFIv1, A650=HFIv2».** Существенные различия — конкретные firmware, память GMU, PDC/RSC, GPU tables и APRIV. Для native A650 backend исходной ячейкой должна быть A650, а A640 полезен как сравнение границы, а не донор всех настроек.

Исследование только исходников, без устройства и без новых бинарных патчей. Android KGSL здесь не интерпретируется: это отдельная ячейка другого исследования.

**Привязка к нашему устройству, patch2:** сохранённый координатором `android-revision-20261118.json` показывает `Adreno650v3` в обоих sysfs model paths, SoC revision2.1/id356. Model getter локального KGSL (`adreno.c:3978–3986`) выводит `PATCH+1`; поэтому v3 согласуется с patch2 и архивным DT chipid06050002. Runtime raw chipid этим JSON не прочитан (sysfs-файла нет, DT read получил Permission denied), поэтому это согласованные независимые свидетельства, не новое чтение silicon register. **Наша mainline ячейка ниже выбрана именно по точной upstream записи06050002**, а не по обобщённому названиюA650. KGSL имя структуры `a650v2` и пользовательское model `v3` принадлежат разным пространствам имен; Windows spoof65a001/model5002b2/family71 не используются для выбора этой ячейки.

## Фиксация источников

Основной срез — upstream Linux **v6.6**, commit [`ffc253263a1375a65fa6c9f62a893e9767fbebfa`](https://github.com/torvalds/linux/commit/ffc253263a1375a65fa6c9f62a893e9767fbebfa). Соответствие release/tag подтверждено [страницей v6.6](https://github.com/torvalds/linux/releases/tag/v6.6); локальные файлы находятся в `data/share/drv/linux-ref/v6.6/drivers/gpu/drm/msm/adreno/`. Все номера строк ниже относятся к этому срезу, если не указано иначе. Названия семейств не заменяют условия и записи точных chip ids.

| Локальный файл | SHA256 |
|---|---|
| a6xx_gpu.c | `224a68f6f3e7b299d94e8a0444c04ff736f2660da5c5d6ab513cc23f63f25e0e` |
| a6xx_gmu.c | `e5b11161e6d2cd3c2cb8d13b9608265516e47cd594b59c6cc21de552c8380a63` |
| a6xx_hfi.c | `61ca2d86145d9b6ddaf02f315a1488643a133e15966dab9a89abffbfb2e2952f` |
| adreno_device.c | `24bbeb7abf29869cc9f1fc61bd313fe03cc6d3132d7e5ed190a98157405a6c31` |

Проверен также указанный локальный `work/scout/refs-a650-20261109/kernel/a6xx_gpu.c` SHA256 `9b725c1c56a9b6b804de0daa899fa03f51ddb6c8253904c77814540d5142f4cd` и соседний a6xx_gmu.c `22bc34dafafff83827901221873c6aa770e20f9c17c60294593245324eee8272`. Этот более поздний по API snapshot содержит A7xx/A8xx и иной preemption код; его upstream tag/commit в доступных метаданных не доказан. Он не смешивается с v6.6 и не называется «текущим mainline». Он подтверждает сохранение отдельных A640/A650 ветвей, но не даёт версионного основания для переноса новых функций.

## Две ячейки A640/A650 × mainline

| Свойство | A640 × mainline v6.6 | A650 × mainline v6.6 |
|---|---|---|
| Точная запись GPU | chip ids `0x06040001`, ADRENO_6XX_GEN2 | chip ids `0x06050002`, ADRENO_6XX_GEN3 |
| Firmware | SQE `a630_sqe.fw`, GMU `a640_gmu.bin`, ZAP `a640_zap.mdt` | SQE `a650_sqe.fw`, GMU `a650_gmu.bin`, ZAP `a650_zap.mdt` |
| GMEM / quirks | 1MiB; cached-coherent quirk | 1MiB+128KiB; cached-coherent **и HW_APRIV** quirks; address-space-size16GiB |
| GMU/HFI route | **nonlegacy**, block firmware loader, newer HFI branch | **nonlegacy**, block firmware loader, newer HFI branch |
| DTCM GMU VA | `0x00040000`,16KiB | `0x10004000`,16KiB |
| GMU external backing в этом Linux policy | ICACHE `0x4000` на256KiB−16KiB, DCACHE `0x44000` на256KiB−16KiB | единая ICACHE/cache область `0x4000` на16MiB−16KiB; отдельная A640 DCACHE не выделяется |
| PDC ownership | CPU программирует PDC sequence/TCS, address offset30090 | `pdc_in_aop=true`, PDC sequence/TCS пропускаются; setup start/enable всё равно выполняется |
| RSCC mapping | `gmu->mmio+0x23000` | отдельный DT resource `rscc` |
| RSC sequencer | 5 слов ветки до650, первое `a7a506a0` | 5 других слов, первое `eaaae5a0` |
| Resume | forced COLD для nonlegacy; GENERAL_7=1, reload FW, HFI setup/start | тот же общий nonlegacy cold path; **дополнительно FALNEXT_INTF/FAL_INTF=1** |
| HFI transport | read/write headers,4-DWORD alignment, HOST2GMU doorbell1; ACK polling | тот же общий механизм; разные PERF/BW содержимое/аппаратные адреса |
| Preemption в этом срезе | a6xx init передаёт1 ring | a6xx init передаёт1 ring; наличие HW_APRIV не является доказательством полного WDDM preemption |

Точные model/firmware/quirks записи: [adreno_device.c:389–431](https://github.com/torvalds/linux/blob/ffc253263a1375a65fa6c9f62a893e9767fbebfa/drivers/gpu/drm/msm/adreno/adreno_device.c#L389). Для нашего06050002 точная запись начинается в408; A64006040001 — в390. Указанный в проекте DT chipid `0x6050002` (`work/dev/gpu-clean/PLAN.md:174`) и fresh Android modelv3 согласуются с A650 patch2 entry; подставленный Windows chip-id не является доказательством silicon revision.

## 1. Legacy — конкретный флаг, не синоним «до650»

В `a6xx_gmu_init` сначала выбирается A650-family cache allocation, затем **отдельно A640-family** с двумя cache allocations. Только следующая ветка A630-family ставит `gmu->legacy=true` и выделяет debug region. Следовательно A640 и A650 не выбирают legacy ветку. Это непосредственно видно в [a6xx_gmu.c:1618–1647](https://github.com/torvalds/linux/blob/ffc253263a1375a65fa6c9f62a893e9767fbebfa/drivers/gpu/drm/msm/adreno/a6xx_gmu.c#L1618).

Legacy HFI startup вызывает INIT, FW_VERSION, PERF_TABLE_v1, BW_TABLE и TEST. Nonlegacy startup обоих GPU вызывает PERF_TABLE, BW_TABLE, CORE_FW_START, START. Nonlegacy queue read/write округляет к4-DWORD границе, legacy — нет. Новые queue types — command1/response2, legacy4/5. [a6xx_hfi.c:28–98,620–685,766–772](https://github.com/torvalds/linux/blob/ffc253263a1375a65fa6c9f62a893e9767fbebfa/drivers/gpu/drm/msm/adreno/a6xx_hfi.c#L620). Под «новее HFIv1» здесь понимается именно доказанная nonlegacy ветка; точную версию произвольного vendor firmware нельзя определять только по marketing model.

## 2. Firmware и память: переносить loader semantics, не имя файла

Nonlegacy loader читает блоки `{addr,size,type,value}`, пропускает нулевые metadata, ITCM/DTCM грузит в соответствующие MMIO windows, остальные payload ищет в external BO. A650 меняет **DTCM base**. [a6xx_gmu.c:672–742](https://github.com/torvalds/linux/blob/ffc253263a1375a65fa6c9f62a893e9767fbebfa/drivers/gpu/drm/msm/adreno/a6xx_gmu.c#L672).

В Linux v6.6 выделение ICACHE16MiB−16KiB — **policy конкретного backend**, а не архитектурное требование единого непрерывного host allocation для Windows. Windows может законно выделять metadata-driven scattered mappings, если **все реально потребляемые GMU VA** отображены с нужными свойствами/временем жизни. Само отличие16MiB/256KiB не доказывает Windows bug. Проверять надо фактический loader, metadata и mappings; имеющийся `firmware_layout.py` уже отделяет payload от reserve.

Log/HFI BO отдельно выделяются по16KiB в uncached GMU range. Linux allocator использует MSM_BO_WC; fixed mappings дополняются MAP_PRIV, dynamic iova range начинается с60000000+PAGE_SIZE. Это CPU cache policy и GMU address/range — разные уровни. [a6xx_gmu.c:1148–1187,1650–1659](https://github.com/torvalds/linux/blob/ffc253263a1375a65fa6c9f62a893e9767fbebfa/drivers/gpu/drm/msm/adreno/a6xx_gmu.c#L1148).

## 3. GENERAL_7 / cold start / RSC и stop

Resume читает GENERAL_7 для warm/cold, но **для обоих nonlegacy принудительно выбирает COLD**, с комментарием о необходимости восстановления icache/dcache. Cold start пишет GENERAL_7=1 перед RSC wake и загрузкой firmware; A650-family дополнительно выставляет FALNEXT_INTF и FAL_INTF. Нет основания переносить vendor A690 retention address по chip-id branch без сверки symbol/resource bases. [a6xx_gmu.c:753–814,982–997](https://github.com/torvalds/linux/blob/ffc253263a1375a65fa6c9f62a893e9767fbebfa/drivers/gpu/drm/msm/adreno/a6xx_gmu.c#L753).

A640 требует локального PDC programming; A650 ownership отдаёт AOP и пропускает sequence/TCS, сохраняя PDC_GPU_SEQ_START_ADDR=0/ENABLE_PDC=80000001. Их RSC sequencer words различаются. Перенос «A640 power block целиком» на A650 неправильный. [a6xx_gmu.c:518–615](https://github.com/torvalds/linux/blob/ffc253263a1375a65fa6c9f62a893e9767fbebfa/drivers/gpu/drm/msm/adreno/a6xx_gmu.c#L518).

Общий graceful shutdown ждёт idle, очищает pending bus transactions, посылает nonlegacy PREPARE_SLUMBER и проверяет busy, затем маскирует host IRQ и останавливает RSC. Force-off при hung идёт отдельным путём: HFI queues stop, IRQ disable, outstanding RPMh drain, fence allow, CM3 reset, bus clear/GPU reset. На suspend потом отключаются GX reference, clocks и CX runtime domain. [a6xx_gmu.c:420–500,874–911,1040–1138](https://github.com/torvalds/linux/blob/ffc253263a1375a65fa6c9f62a893e9767fbebfa/drivers/gpu/drm/msm/adreno/a6xx_gmu.c#L1040).

Важное ограничение сравнения: init этого среза выбирает `GMU_IDLE_STATE_ACTIVE` (1582), поэтому нельзя объявлять mainline-v6.6 эквивалентом vendor IFPC/preemption/power policy. Рабочий mainline путь показывает реализуемость протокола, но не подтверждает все глубокие idle-переходы Windows.

## 4. HFI IRQ: разные направления не смешивать

Оба GPU пишут HOST2GMU_INTR_SET=1 после публикации сообщения. Ответ ожидается polling GMU2HOST_INTR_INFO MSGQ; при наличии ACK код очищает INFO и читает response queue. Это **host-side polling ACK**, а не wakeup RX-потока по message IRQ. [a6xx_hfi.c:65–166](https://github.com/torvalds/linux/blob/ffc253263a1375a65fa6c9f62a893e9767fbebfa/drivers/gpu/drm/msm/adreno/a6xx_hfi.c#L65).

При этом mainline всё равно запрашивает DT host IRQ `hfi` и `gmu`. HFI IRQ handler здесь обслуживает CM3_FAULT; A6XX_HFI_IRQ_MASK включает только CM3 fault. GMU IRQ — watchdog, AHB/fence errors. Эти host IRQ не являются номером0x24 внутри firmware NVIC, который сейчас исследуется FWT4. Отсутствие host message IRQ в Windows само по себе не доказывает невозможность HFI ACK polling: mainline использует polling. [a6xx_gmu.c:36–77,841–857,977–1008,1678–1686](https://github.com/torvalds/linux/blob/ffc253263a1375a65fa6c9f62a893e9767fbebfa/drivers/gpu/drm/msm/adreno/a6xx_gmu.c#L36).

## 5. MMU / caches / preemption и GPU tables

- Общий GPU context switch packet path получает TTBR/ASID, посылает CP_SMMU_TABLE_UPDATE4 с CONTEXTBANK0, сохраняет TTBR и инвалидирует UCHE. Это конкретный общий Linux ring protocol, не готовое доказательство правильности Windows CB/ASID или current root. [a6xx_gpu.c:103–176](https://github.com/torvalds/linux/blob/ffc253263a1375a65fa6c9f62a893e9767fbebfa/drivers/gpu/drm/msm/adreno/a6xx_gpu.c#L103).
- A640 и A650 имеют разные HWCG/protect tables. A650 использует a650_protect и HW_APRIV; A640 default protect. A640 программирует UCHE_GMEM_RANGE от100000, A650-family этот путь пропускает. Общие GBIF/ROQ ветви не делают остальные таблицы тождественными. [a6xx_gpu.c:482–590,737–910,1252–1291,1377–1384](https://github.com/torvalds/linux/blob/ffc253263a1375a65fa6c9f62a893e9767fbebfa/drivers/gpu/drm/msm/adreno/a6xx_gpu.c#L1252).
- Оба info records объявляют cached-coherent quirk; A650 дополнительно HW_APRIV. Это declared capabilities драйвера, не измерение coherency текущего Windows mapping. MMU page-table walker LLCC cache quirk выбирается по реальному capability/LLC наличию, а не только имениA650. [a6xx_gpu.c:2127–2159,2339–2340](https://github.com/torvalds/linux/blob/ffc253263a1375a65fa6c9f62a893e9767fbebfa/drivers/gpu/drm/msm/adreno/a6xx_gpu.c#L2127).
- В проверенном v6.6 A6xx init передаёт **1 ring** (`adreno_gpu_init(...,1)`,2349–2352); CP_ME_INIT общий8-DWORD/mask2f. Это ограниченный рабочий scheduling path, не заявление об отсутствии аппаратного preemption. Поздний unpinned snapshot имеет optional nr_rings4 по enable_preemption/quirk (2750–2754), но не даёт оснований назвать preemption одинаковым для точных A640/A650 без связанного info-table/revision и фиксированной версии. [a6xx_gpu.c:1023–1056,2348–2354](https://github.com/torvalds/linux/blob/ffc253263a1375a65fa6c9f62a893e9767fbebfa/drivers/gpu/drm/msm/adreno/a6xx_gpu.c#L2348).
- SQE checks различаются: A640 использует a630_sqe с whereami-version gate, A650 — a650_sqe и>=095. Не менять firmware только по числу650 в названии семейства. [a6xx_gpu.c:1059–1123](https://github.com/torvalds/linux/blob/ffc253263a1375a65fa6c9f62a893e9767fbebfa/drivers/gpu/drm/msm/adreno/a6xx_gpu.c#L1059).

## 6. Приоритет native backend переноса

1. **A650-specific native backend для GMU transport и lifecycle**: реальный chip/revision без spoof, точная GMU block map, законные cached/uncached VA mappings, A650 DTCM, named RSCC resource и AOP-owned PDC. Матрица A640 полезна для проверки, какие ветви требуется исключить.
2. Переносить state machine start→HFI tables→CORE_FW_START→START, doorbell/ACK visibility и раздельные graceful/force recovery, сохраняя различие polling ACK и fault IRQ. Не начинать с массового переноса HWCG/IFPC/preemption.
3. Зафиксировать минимальный submit/context-switch/fence путь по A650 tables и actual SMMU aperture/CB; одно кольцо является возможной стартовой целью native backend, но совместимость с WDDM scheduler/DDI надо реализовать отдельно, не подделывать preemption completion.
4. После воспроизводимых start/render/recovery расширять DVFS/bus votes, preemption, IFPC и display integration. HFI BW tables v6.6 для A640/A650 имеют TODO/single-off-entry политику и разные BCM адреса; этот упрощённый Linux policy не является готовой таблицей всех Windows performance states. [a6xx_hfi.c:347–420](https://github.com/torvalds/linux/blob/ffc253263a1375a65fa6c9f62a893e9767fbebfa/drivers/gpu/drm/msm/adreno/a6xx_hfi.c#L347).

Вывод для текущего проекта: mainline подтверждает, что A640 и A650 делят значительную часть nonlegacy HFI transport, но не допускает подмену A650 аппаратного профиля на A640/A690. Прямое kernel-source сопоставление может задать native low-level backend; оно само не заменяет Windows WDDM integration и не является доказанным исправлением текущего HFI stall.
