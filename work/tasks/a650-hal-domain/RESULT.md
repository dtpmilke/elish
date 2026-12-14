# Управляемый домен GMU для Windows ARM64

Рабочее дерево от ../a650-gmu-oob. Только ПК. Пакет не подписывали и не устанавливали. Профиль ROOT сохранил прежнюю версию INF. Внутренний интерфейс grant теперь v3, runtime v10. Для использования нового контракта нужен согласованный поставщик платы.

## Перенос из Linux

В [Linux v6.6, a6xx_gmu.c](https://github.com/torvalds/linux/blob/v6.6/drivers/gpu/drm/msm/adreno/a6xx_gmu.c) GMU получает собственное пространство до 0x80000000. Локальная копия в data/share/drv/linux-ref/v6.6/drivers/gpu/drm/msm/adreno/a6xx_gmu.c, строки 1137–1201. [Описание SM8250](https://github.com/torvalds/linux/blob/v6.6/arch/arm64/boot/dts/qcom/sm8250.dtsi) различает потоки графики и GMU. В Windows для этого реализован отдельный управляемый домен HAL. Новый путь оставляет все шесть IOVA явными. Три участка кэша и фиктивная страница заданы профилем, адреса HFI и журнала обязан подтвердить поставщик.

## Windows

1. В src/elish_platform_owner.h и src/elish_platform_owner.c выбирается один из трёх вариантов — закреплённый поставщиком домен HAL, внешний провайдер страниц или новый домен Windows по ElishGmuAcpiStream. Для последнего плата закрепляет GPU0 и MMU1, тип трансляции и выделенный когерентный вход до завершения очистки.
2. В src/elish_gmu_wdk_map.c после подтверждения reset CM3 вызываются [IoGetIommuInterfaceEx](https://learn.microsoft.com/en-us/windows-hardware/drivers/ddi/wdm/nf-wdm-iogetiommuinterfaceex) и [QueryInputMappings](https://learn.microsoft.com/en-us/windows-hardware/drivers/ddi/wdm/nc-wdm-iommu_query_input_mappings). Проверяется единственное совпадение входного идентификатора GPU0. При нехватке места предусмотрен один повтор до 64 КиБ. Номер SID, номер банка и позиция в списке не служат заменой идентификатора. Проверка владельца обязательна.
3. [CreateDevice](https://learn.microsoft.com/en-us/windows-hardware/drivers/ddi/wdm/nc-wdm-iommu_device_create) получает [конфигурацию ACPI](https://learn.microsoft.com/en-us/windows-hardware/drivers/ddi/wdm/ns-wdm-iommu_device_creation_configuration_acpi) для одного входа. Проверяется бит выбранного типа по [QueryAvailableDomainTypes](https://learn.microsoft.com/en-us/windows-hardware/drivers/ddi/wdm/nc-wdm-iommu_device_query_domain_types). В WDK 26100 wdm.h 41396–41404 вызов возвращает VOID. Используются [CreateDomainEx](https://learn.microsoft.com/en-us/windows-hardware/drivers/ddi/wdm/nc-wdm-iommu_domain_create_ex), [AttachDeviceEx](https://learn.microsoft.com/en-us/windows-hardware/drivers/ddi/wdm/nc-wdm-iommu_domain_attach_device_ex) и [MapLogicalRangeEx](https://learn.microsoft.com/en-us/windows-hardware/drivers/ddi/wdm/nc-wdm-iommu_map_logical_range_ex). В новом домене применяется явная адресация без логического аллокатора HAL.
4. Первый токен живёт до конца удаления домена. После обратного снятия отображений и успешной синхронизации выполняются отключение только собственной успешной привязки, удаление домена и удаление токена устройства. Отказ сохраняет незавершённую операцию для повтора. Повтор не снимает те же страницы второй раз.

## Проверки

Третий прогон завершился с кодом 0. В tests-run.log 110–111 проверены 33-й вход, изменение размера, предел выделения, 14 имитаций отказов и повтор очистки. Строки 625, 633, 749 показывают цепочку из шести отображений, HFI, OOB и повтор detach с удержанием DDR. Во втором прогоне /analyze выдал C6014 (cycle2-analyze.log 13–14). В окончательном коде буфер повторного запроса освобождается безусловно. build-run.log 99–101, 157 и 175 подтверждает ARM64, /analyze, InfVerif, Inf2Cat и ApiValidator. В render-only-arm64/out/ElishGpu0Lower.map 142 присутствует импорт IoGetIommuInterfaceEx. См. также lifetime.log, mmu1-run.log и apss-run.log.

## Что не подтверждено

Сохранённая таблица Windows E190 не показала IORT, см. ../gpu0-trial-20261213/end-to-end/gmu-owner/RESULT.md 3–15. Наличие HAL-привязки для GMU на текущей Windows неизвестно. Число 0x91 существует только в tests/mock_hal_stream.h. Отсутствие идентификатора или разрешения владельца прерывает запуск. Для платы остаются реальный источник grant v3, выделенный поток GMU или подтверждённый драйвер MMU1, питание CX и общий арбитр APSS/DDR. Требуются аппаратные HFI, fence, остановка, проверка VidMm и D3D. Этот прогон не обращался к планшету.
