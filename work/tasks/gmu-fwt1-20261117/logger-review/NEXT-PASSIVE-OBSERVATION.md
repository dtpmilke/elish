# После RET1: независимый пассивный признак CM3

**NOT READY для нового live MMIO-съёма.** Найден существующий firmware-owned fault/breadcrumb канал, но безопасный Windows capture в нужной фазе ещё не доказан. Сейчас не предлагается ни произвольная RAM, ни будящий heartbeat, ни новый patch. Минимальный следующий офлайн-scout — проследить штатное чтение/копирование DTCM этих полей в qcdx на самом раннем init failure и наблюдать уже полученные данные до cleanup/NMI/reset.

## Зачем следующий признак

RET1 не устранил HFI: trapped HFI имел counter4/start3, Q0 seq41 не прочитан, Q1/Q2 пусты. Это не первый аппаратный timeout и не доказательство, что процессор CM3 остановился.

FWT4B доказал транспорт наблюдателя на59 отдельных парах IRQ marker slotN→RX slotN+1, но в post-SMMU snapshot pending136–138 остаются без RX. Отсутствие нового marker не разделяет потерянное уведомление, остановку всего CM3 и остановку logger до commit. Поэтому просто ещё один HFI ring dump или изменение retention не отвечает на ключевой вопрос.

Нужны две разные категории сведений: (1) пассивное fault/sleep состояние, способное дать положительное объяснение; (2) независимое свидетельство продолжающегося исполнения, способное исключить полный stop. Найденное ниже помогает(1), но **не является доказанным непрерывным heartbeat(2)**.

## Входы и метод

- Оригинал `work/dev/d6-gpu/a650_gmu.bin`, SHA256 `df79fa8482fcc7587bb239b9c9e2b24bce4729893b990fe3f82b30da8175b01c`.
- p1x unsigned SHA256 `9a261773186e662603fb1478be184de0dee5418571c00edf02a55b2f9a6020ce`.
- Локальный pinned mainline v6.6 `data/share/drv/linux-ref/v6.6/drivers/gpu/drm/msm/adreno/a6xx_gmu.c`, SHA1 `77e682fa7c123a68398b056d1857c6dbc7ed76f6`.
- Локальные Xiaomi KGSL `adreno_a6xx_gmu.c`, `kgsl_gmu.c/h`, `a6xx_reg.h`. Фактический SHA1 `adreno_a6xx_gmu.c` в текущем дереве `0b0dd8b132370575b16b2a3d852d0742d2e8fa7c`; header SHA1 `e50c99bf348c4f5056051e9d860c957ab86d1460`. Старый hash из audit17 не подменяет эту повторную проверку.
- Скрипт `logger-review/passive_audit.py`: чтение точных payload через firmware_layout, Capstone, PE; сырой вывод `passive-raw.txt`. Код/прошивка не менялись, устройство не использовалось.

## Кандидат1: штатный DTCM breadcrumb

KGSL `adreno_a6xx_gmu.c:397–404` явно описывает breadcrumb: firmware virtual mapping указывает на **DTCM byte offset0x3fdc**, и при boot-timeout драйвер читает `A6XX_GMU_CM3_DTCM_START + (0x3fdc>>2)`.

Это соответствует реальному firmware:

- Загруженный payload `0x10007fdc` имеет исходное первое слово `0xffffffff`.
- HardFault vector entry@0xc=0x99, Thumb code@0x98 выбирает MSP/PSP и передаёт frame в5224. После возврата@ac читаетliteral@bc=`0x10007fdc`, выполняет `(old<<8)+4` и сохраняет@b8. Это существующий breadcrumb, не свободная диагностическая ячейка.
- Полное перечисление всех lowbyte codes/пользователей breadcrumb в этой задаче не выполнялось. Только конкретный HardFault append4 подтверждён, не произвольная трактовка любого значения4.

Breadcrumb после конкретного fault в согласованной boot generation может дать независимую положительную причину остановки обработки HFI. Его неизменность не доказывает исполнение, а4 как последний байт без проверки generation/других paths не является самодостаточным диагнозом.

## Кандидат2: существующий exception record с PC и SCB fault status

Firmware5224:

- guard10004234 проверяется/ставится в1 перед записью (522e..523a); повторный вызов приguard1 возвращается. Значит record может относиться к первому fault эпохи, и guard1 сам по себе не commit-флаг полноты.
- Literal5344=`0x100054a0` — firmware-owned destination. 523e..525c копируют первые8 слов exception frame: r0/r1/r2/r3/r12/LR/PC/xPSR. Сохранённый frame-PC находится вrecord+18.
- Дальше сохраняется дополнительный register/context state. 5314..533a читает SCB изliteral5348=`0xe000ed28`: CFSR→record+f0, HFSR(+4)→+f4, MMFAR(+c)→+f8, BFAR(+10)→+fc.

Это может отличить настоящий firmware exception от простого отсутствия HFI IRQ, если record снят до reset и привязан к правильному поколению. Оно не даёт непрерывной «CM3 жив» метрики, не снимает NVIC pending и не доказывает отсутствие fault, если поля нулевые/старые.

## Адресное соответствие и почему это пока не live-ready

KGSL header `a6xx_reg.h:991` задаёт DTCM_START=0x1c400 (word register units). KGSL loader `adreno_a6xx_gmu.c:568–577` переводит DTCM virtual address относительно memdesc.gmuaddr в этот register window; `kgsl_gmu.c:52–55` задаёт DTCM virtual base `SZ_256M+SZ_16K=10004000` в неlegacy VMA.

С учётом ранее проверенного GFX base03d00000 и Windows GFX_REG_CONT03d60000:

| Объект | Firmware VA | DTCM offset | Вычисленный offset от Windows GMU/GFX_REG_CONT |
|---|---|---|---|
| guard exception |10004234 |234 |11234 |
| exception record |100054a0 |14a0 |124a0 |
| breadcrumb |10007fdc |3fdc |14fdc |

Формула window: `0x1c400*4 - 0x60000 = 0x11000`, затем прибавляется DTCM offset. Это **адресное соответствие**, не утверждение, что чтение сейчас безопасно.

Сохранённый RET1 H действительно имеет `[H+18]=ffff840152974000` и `[H+20]=03d60000`; FWT4B имел другойVA. ACPI `_CRS` описывает GFX_REG_CONT размер3f000, поэтому вычисленные offsets входят в физический ресурс. **Эти историческиеVA нельзя повторно использовать.** В H blobs нет содержимого pointed-to DTCM и нет proof текущих clocks/domain state.

KGSL читает breadcrumb внутри собственного power/start sequencing. Наличие mapped VA и вхождение в ресурс не доказывают AHB/FAL access safety в момент Windows HFI timeout/SLUMBER. На планшете уже были сбои от неподготовленного MMIO. Поэтому прямой `dd [H+18]+14fdc` или дамп+124a0 в новом пресете без следующего доказательства **не принят**.

## Проверенные, но недостаточные status-кандидаты

- Pinned mainline v6.6 `a6xx_gmu.c:177–195` и KGSL `adreno_a6xx_gmu.c:923–979` используют RPMH_POWER_STATE и SPTPRAC_PWR_CLK_STATUS для idle/power state. Это состояние питания, не счётчик исполнения CM3. KGSL отдельно запрещает GX-register access, если GX выключен. Аналогичный gate нельзя пропустить на Windows.
- Mainline v6.6 `a6xx_gmu.c:59–73` проверяет CM3_FAULT в GMU2HOST_INTR_INFO и запускает fault handling. Положительный fault-bit полезен; отсутствие бита не доказывает работу CM3. Новый raw read ещё требует safety gate; CLR — отдельная запись с побочным эффектом и не часть пассивного snapshot.
- SYSRESET/FW_INIT_RESULT/HFI_CTRL_STATUS показывают reset/boot/HFI handshakes, а не продолжающееся исполнение. `CM3_FW_BUSY` есть в header, но семантика и owner всех записей не доказаны; объявлять его heartbeat нельзя.
- HOST2GMU_INTR_RAW_INFO/EN могут помочь pending/mask diagnosis, но их безопасный read и связь с NVIC state также не доказаны. Наличие названия регистра не является допуском.
- AO timer/logger timestamps показывают работающий таймер, не исполнение инструкции CM3; периодический wakeup специально не предлагается.

## Минимальный следующий офлайн-scout

1. На точном p1x проследить существующее DTCM чтение/копирование breadcrumb/exception record на early init failure. Начать с резидентного error logger497/LR2bec5c и вызывающего boot/init пути: H-OBS может ставиться уже после нескольких init timeouts.
2. Установить, сохраняет ли драйвер уже прочитанный breadcrumb/record в host-owned ordinary RAM или в аргументы logger доcleanup. Если да — наблюдать **эти существующие данные** с проверенным ABI и поколением; не добавлять новый MMIO-read в KD.
3. Доказать lifetime, bounds и generation host copy. Если копии нет, разобрать power/access gate существующего driver read, его порядок до NMI/reset и реальныеVA/размер mapping; только затем отдельно рассматривать gated capture. Здесь такой gate ещё не установлен.
4. Сначала снять ранний исходный отказ, а не продолжать через несколько recoveries и считать post-reset данные исходным событием. Не вызывать NMI или reset ради получения «пассивного» snapshot: qcdx2b6808 сам меняет WDOG/NMI/CM3_CFG и тем самым меняет исследуемое состояние.

До выполнения этих пунктов **нет готового live-пресета, который достоверно разделяет lost IRQ и stopped CM3**. Есть конкретный существующий fault-state канал, который делает следующий scout ограниченным и проверяемым. Если он выдаст fault, это сузит причину положительным свидетельством; если нет — всё ещё понадобится действительно независимое исполнение/состояние без нового непрозрачного хранения.
