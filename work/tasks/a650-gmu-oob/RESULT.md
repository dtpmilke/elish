# Adreno 650 на elish. Запрос GPU_SET через GMU

Изолированная ветка от ../a650-shared-power. Подписи, установки, запуска Windows и доступа к планшету не было. Внешние источники использованы для сверки протокола. Совместимость с конкретной прошивкой Windows на устройстве не подтверждена.

## Сопоставление с Linux и WDK

- [Linux v6.6, a6xx_gmu.c](https://github.com/torvalds/linux/blob/v6.6/drivers/gpu/drm/msm/adreno/a6xx_gmu.c), функции a6xx_gmu_resume и a6xx_gmu_set_oob. Для A650 раннее удержание домена GX обеспечивает учёт ссылок. После запуска GMU и HFI фактический запрос делает драйвер через OOB. [a6xx_gpu.c](https://github.com/torvalds/linux/blob/v6.6/drivers/gpu/drm/msm/adreno/a6xx_gpu.c) использует GPU_SET при настройке GPU и снимает его по завершении инициализации.
- В data/share/drv/linux-ref/xiaomi-elish-r-oss/drivers/gpu/msm/ сверены kgsl_gmu_core.h 64, adreno_a6xx_gmu.c 598–663, a6xx_reg.h 1053–1056 и adreno.c 2070, 2252–2270. Для GPU запрос использует бит 30, ответ и снятие — бит 31 в разных регистрах. В окне GMU родительского ресурса CLR, INFO и SET находятся на смещениях 0x1e644, 0x1e648 и 0x1e650. Нумерация DWORD в старых сгенерированных заголовках Linux относительная.
- В Windows используются [DxgkCbMapMemory](https://learn.microsoft.com/en-us/windows-hardware/drivers/ddi/dispmprt/nc-dispmprt-dxgkcb_map_memory), [READ_REGISTER_ULONG](https://learn.microsoft.com/en-us/windows-hardware/drivers/ddi/wdm/nf-wdm-read_register_ulong) и [WRITE_REGISTER_ULONG](https://learn.microsoft.com/en-us/windows-hardware/drivers/ddi/wdm/nf-wdm-write_register_ulong). Реализация использует ранее проверенное окно из ресурсов адаптера. Новые физические области не запрашиваются. [DxgkCbSetPowerComponentActive](https://learn.microsoft.com/en-us/windows-hardware/drivers/ddi/d3dkmddi/nc-d3dkmddi-dxgkcb_setpowercomponentactive) учитывает активную ссылку компонента. Для доступа к GX дополнительно проверяются ответ GMU и статус питания.
- В [sm8250.dtsi](https://github.com/torvalds/linux/blob/v6.6/arch/arm64/boot/dts/qcom/sm8250.dtsi) GMU и GPU имеют разные потоки SMMU. Для Windows требуются выделенный домен [DMA_IOMMU_INTERFACE_V2](https://learn.microsoft.com/en-us/windows-hardware/drivers/ddi/wdm/ns-wdm-dma_iommu_interface_v2) либо рабочий поставщик MMU1. Запись из DTS сама по себе домен Windows не создаёт.

## Решения и ограничения

В src/elish_platform_owner.h 28–31 выбор gx_oob требует подтверждения non-legacy GMU и исключительного владения запросом и ACK. Одновременная передача внешнего confirm_gx_hold запрещена. При нулевом флаге сохраняется прежний путь. Контракты grant v2 и runtime v10 меняют внутренний ABI, поэтому нижний драйвер, библиотеку и минипорт нужно собирать вместе. Номер ROOT INF оставлен без изменения.

В src/a650_board.c 116–160 и src/a650_windows_io.c 289–356 после шести ACK HFI выполняется запрос, затем проверка шины и состояния GX до ZAP. На таймаут отведено 100 интервалов по 100 мкс. Сброс только своего ACK сохраняет остальные события. Замечание S2 ревью о запоздалом ACK закрыто повторной проверкой после reset CM3 перед закрытием MMIO. Если очистка не подтверждается, питание и окно сохраняются для повторной проверки.

**Отличие от Linux.** Для первого запуска выбран режим удержания GPU_SET до остановки SQE и последнего доступа к GPU согласно src/a650_engine.h 143–146. Он может повысить расход энергии. До подтверждения передачи управления runtime PM этот режим нельзя считать штатным энергосбережением. Его не включали на устройстве.

## Проверка на ПК

Второй прогон прошёл. tests-run.log 605–606, 623, 627, 631 и 746 фиксирует задержанный, пропавший и старый ACK, отказ CM3, восстановление, сохранение MSGQ и повторный запуск WDDM после gx-timeout. build-run.log 99–101, 157 и 175 подтверждает ARM64, /analyze, InfVerif, Inf2Cat и ApiValidator. Дополнительные журналы mmu1-run.log, apss-run.log и lifetime.log.

Остаётся фактическая привязка к владельцу APSS/DDR, CX и MMU1. По ../gpu0-trial-20261213/end-to-end/windows-pep-icb/RESULT.md 5 доступный PEP0 не выдаёт такой интерфейс. На устройстве нужно отдельно подтвердить версию GMU, владение OOB, реальный ACK, состояние GX, fence и возврат ресурсов. Вывод D3D не проверялся.
