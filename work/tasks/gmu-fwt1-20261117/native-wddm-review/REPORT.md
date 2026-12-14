# Собственный A650-драйвер: предметная оценка пути

Дата: 18.11.2026. Только чтение локальных исходников и первичной документации Microsoft. Драйверы не создавались, устройство/KD/подпись не затрагивались.

## Решение

**Собственный исходный A650 hardware backend имеет смысл. Полная перепись WDDM+Direct3D сразу не является самым коротким следующим этапом.** Практический путь: управляемый backend GMU/HFI и выполнения команд → GPU copy/fill с настоящим fence → render-only WDDM miniport → решение о совместимости Qualcomm UMD либо собственном UMD.

Это инженерная рекомендация, а не установленная оценка сроков. Смена языка реализации не устранит необходимость разобраться с теми же power/MMU/IRQ-переходами. Её выигрыш — явное состояние, проверяемые структуры, журналирование и отсутствие донорских ветвей выбора GPU.

## Что уже есть в нашем исходном коде

Просмотрены `work/dev/elishgpu/src/elishgpu.c`, `work/dev/elishgpu-d/src/elishgpu.c`, их REPORT.md, `data/share/src/elishdod`, `work/dev/gpu-clean/PLAN.md`, `docs/GPU-PLAN-NO-CRUTCHES-2026-11-12.md` и локальный KGSL.

| Компонент | Проверенный объём | Чего он не даёт |
|---|---|---|
| `elishgpu` | ARM64 WDM snapshot: gated read-only MMIO, регистры GPU/GMU/SMMU, guards, журнал | Нет записи MMIO, HFI producer, загрузки firmware, submit/fence; `DispIoctl` возвращает STATUS_INVALID_DEVICE_REQUEST (`src/elishgpu.c:1651`) |
| `elishgpu-d` | Тот же snapshot плюс gated чтение display/DSI/PLL | Это не выполняющий команды GPU backend; собственный header и REPORT явно read-only |
| `elishdod` | Настоящий display-only miniport: `KMDDOD_INITIALIZATION_DATA`, VidPN/PresentDisplayOnly; регистрация через `DxgkInitializeDisplayOnlyDriver` (`bdd_ddi.cxx:33–67`) | Нет render-DDI/3D acceleration. Код не является готовым KMD для Qualcomm UMD |
| Донорский qcdx / рабочий A640 | Рабочий эталон Windows-порядка вызовов и аппаратных протоколов; текущая линия уже дала короткий D3D11 render | В исследованной исходной базе не обнаружены исходники полноценного qcdx renderer. Наличие рабочего бинарника не доказывает возможность непосредственно линковать его части или совместимость UMD с новым KMD |

Последний вывод ограничен просмотренными каталогами, а не утверждением об отсутствии исходников где-либо вообще. Поиск `DxgkInitialize/DRIVER_INITIALIZATION_DATA/DxgkDdiSubmitCommand/DxgkDdiCreateAllocation/DxgkDdiBuildPagingBuffer` в `data/share/src` и обоих elishgpu нашёл только display-only регистрацию.

## Что Linux реально может предоставить

Из Linux переносится аппаратная логика и форматы, с заменой OS-зависимого слоя и явным владением ресурсами. Это не обычная перекомпиляция KGSL под Windows.

| Linux A650/KGSL | Переиспользуемая сущность | Собственная Windows-реализация |
|---|---|---|
| `adreno_a6xx_gmu.c:363,414,1060–1155` | GMU firmware/start, HFI enable, retention/RSC-порядок | Platform power interface, firmware backing/mapping, строгий state machine start/stop/reset |
| `kgsl_hfi.c:40,99,181,296` | Форматы очередей, read/write, memory ordering, seq/ACK | Собственные DMA-buffer objects, cache policy/barriers, IRQ/DPC/wait timeout и сериализация |
| `adreno_a6xx.c:413–618` | CP/SQE init, HW tables, protected/secure initialization | Windows resource and power ownership, согласованные hardware caps |
| `adreno_ringbuffer.c:184,480` | Packet construction, ring submit, timestamp conventions | Submit path, lifetime/pinning, GPU address validation, completion IRQ/fence |
| `kgsl_mmu.c`, `kgsl_iommu.c` | GPU page-table/context and IOMMU knowledge | Windows DMA/IOMMU integration, allocation mapping, WDDM GPUVA/paging DDIs; отдельное покрытие root/context switches |
| `adreno_a6xx_preempt.c`, callbacks in `adreno_a6xx.c:1445` | Context save/restore и preemption hardware path | Реальные scheduler completion/preemption notifications, reset/TDR semantics |
| Linux display/DSI techpack | Панель, PHY/clock/reset timing | Отдельный display backend с VidPN/DSI/power ownership; не обязательный первый этап renderer |

Нельзя одновременно позволять qcdx и новому backend управлять одними GPU/MMU/IRQ/power-ресурсами. Существующие PEP/ACPI/SMMU-компоненты нужно включить в явный контракт единственного владельца; «перенести Linux и писать регистры параллельно донору» не является архитектурой.

## Windows-документация действительно даёт основу

WDDM разделяет KMD и UMD; Microsoft описывает общий контракт с Dxgkrnl, VidMm и VidSch. Однако vendor-specific данные между UMD и KMD остаются частью собственного протокола. `DXGKARG_CREATECONTEXT.pPrivateDriverData` передаёт блок от UMD к miniport; аналогичные private allocation data должны быть понятны конкретному KMD. Следовательно **совместимость A640 UMD с новым A650 KMD является отдельной проверяемой задачей**, а не следствием общей версии WDDM. [WDDM architecture](https://learn.microsoft.com/en-us/windows-hardware/drivers/display/windows-vista-and-later-display-driver-model-architecture), [CreateContext](https://learn.microsoft.com/en-us/windows-hardware/drivers/ddi/d3dkmddi/ns-d3dkmddi-_dxgkarg_createcontext), [CreateAllocation](https://learn.microsoft.com/en-us/windows-hardware/drivers/ddi/d3dkmthk/ns-d3dkmthk-_d3dkmt_createallocation).

Для изоляции renderer официальный render-only вариант позволяет реализовать render-DDI без display-DDI либо сообщить нулевое число VidPN sources/targets. Это снимает первый объём работы по панели, но не снимает memory management, scheduling, fences и recovery. [Driver and feature caps](https://learn.microsoft.com/en-us/windows-hardware/drivers/display/wddm-driver-and-feature-caps).

**Особенно полезно на нашей Windows 24H2:** WDDM 3.2 kernel-mode-testing позволяет проверять KMD без D3D runtime/UMD. KMD реализует `DXGK_FEATURE_KERNEL_MODE_TESTING`/`pfnBuildTestCommandBuffer`, test contexts/queues без private driver data и команды GPU COPY/FILL. Это официальный способ получить маленькую доказуемую цель до решения UMD ABI. Он требует test-signing и уже работающих GPUVA, context, submit и completion; не является заменой этих подсистем. [Kernel-mode testing of WDDM features](https://learn.microsoft.com/en-us/windows-hardware/drivers/display/kernel-mode-testing-of-wddm-features).

У Microsoft есть исходный [render-only sample](https://github.com/microsoft/graphics-driver-samples/tree/master/render-only-sample) с roskmd/rosumd/roscommon и VC4-специфичными частями. Его можно использовать для структуры DDIs и совместного private ABI, но это не Adreno implementation. Наш elishdod родственен другой категории — [KMDOD sample](https://github.com/microsoft/Windows-driver-samples/blob/main/video/KMDOD/README.md), предоставляющей display-only функциональность.

## Минимальные честные этапы и критерии

1. **Исходный hardware backend без WDDM renderer.** Выделенные `platform/mmu/gmu_hfi/cp_ring/irq` модули. Сначала firmware start, HFI command/ACK и повторные stop/start с зафиксированными timeout/seq/power-состояниями. Приёмка — действительные ACK и стабильные повторные переходы; регистрация device и успешный DriverEntry этого не доказывают.
2. **Одна выполняющаяся GPU-команда.** Собственные allocation/mapping, проверенная packet sequence, GPU fill/copy либо write-fence, IRQ и readback. Приёмка — содержимое буфера изменено GPU, fence продвинулся, работа не подменена CPU memcpy. Затем несколько contexts/roots и recovery после управляемого timeout.
3. **Render-only WDDM оболочка.** Bind к GPU resource owner, необходимые initialization/query/allocation/paging/context/submit/interrupt/reset DDIs; точные caps только для реализованных возможностей. На 24H2 — kernel-mode-testing copy/fill как независимая приёмка. Пустые callbacks с возвратом SUCCESS не дают работающего WDDM renderer.
4. **Direct3D.** Либо документировать достаточный private ABI имеющегося A640 UMD и доказать пару allocation/context/submit/format/caps, либо делать собственный UMD/компилятор/command emission. Это отдельный крупный объём; наличие Linux kernel driver его не покрывает. Только после настоящего D3D readback переходить к display integration и длительной работе.

**Рекомендация для текущего проекта:** начинать исходную линию с этапа1, сохранив p1x как контроль и способ сравнить аппаратное поведение. Первая полезная поставка — узкий A650 backend с выполняемым HFI/submit/fence тестом, не новый `.sys`, который только регистрируется. Маленький проверяемый retention-кандидат донора может продолжаться отдельно как эксперимент совместимости, но не должен называться собственным драйвером.
