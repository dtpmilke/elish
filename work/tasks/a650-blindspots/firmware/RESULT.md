# Офлайн-аудит firmware и HFI A650 v0.7

Воспроизведён отказ обработки HFI v2 START ACK. Вход с типом ACK, успешным статусом и точным echo текущего запроса отбрасывается по outer ID. Штатный мок использует outer ID 126, а настоящий START ACK в сохранённой очереди FWT4B использует ID 10.

## HFI START и точный echo

Сырой `fwt4b-post-20261118-hfi-qdata.bin` имеет SHA-256 `d24a45f3e86f78b2635ff6ab99c151c373fbc2143088b0d3e0daa23a0802e6e6`. По DWORD-позициям очередей получены следующие пакеты. [Сырая очередь](../../../runs/fwt4b-post-20261118-hfi-qdata.bin) · [Вывод проверки](evidence.log)

| Позиция | Слова | Значение |
|---|---|---|
| Q0 `0xC4` | `1300020a 00000000` | Команда START, sequence `0x130`, ID `10`, размер 2 DWORD в протоколе старого QCDX. |
| Q1 `0xBC` | `0041030a 1300020a 00000000 00000000` | ACK type `1`, outer ID `10`, 3 DWORD, полный echo исходного заголовка, статус 0. Четвёртый DWORD вне размера пакета. |
| Q1 `0xD0` | `0091031e 1350041e 00000000 00000000` | ACK для команды `0x1E`. Это запись, которую v0.7 уже подаёт в мок как посторонний ответ. |

В Q1 обнаружены 23 сохранённых START ACK с outer ID 10 и echo START длиной 2 DWORD. У Xiaomi elish ACK v2 распознаётся по полю TYPE. ID 126 в том же исходнике помечен устаревшим для v2. Linux v6.6 ждёт соответствия sequence из `ret_header`. Оба референса определяют `hfi_start_cmd` как один DWORD, поэтому команда v0.7 и старый QCDX имеют разные wire-размеры при общем ID. Это основание сохранить проверку echo для текущей команды и отдельно подтвердить поддерживаемый размер запроса на unmodified firmware. [Xiaomi v2 receive](../../../../data/share/drv/linux-ref/xiaomi-elish-r-oss/drivers/gpu/msm/kgsl_hfi.c#L578) · [Xiaomi IDs и START](../../../../data/share/drv/linux-ref/xiaomi-elish-r-oss/drivers/gpu/msm/kgsl_hfi.h#L166) · [Linux START](../../../../data/share/drv/linux-ref/v6.6/drivers/gpu/drm/msm/adreno/a6xx_hfi.h#L154) · [Linux receive](../../../../data/share/drv/linux-ref/v6.6/drivers/gpu/drm/msm/adreno/a6xx_hfi.c#L146)

Локальный C-прогон неизменённого `start_hfi_v2` посылает `0x1300010A`. Буквальный FWT4B ACK ожидаемо устаревший для этого запроса, поскольку его echo `0x1300020A`. При изменении только echo на точно посланный заголовок возникает 10 001 опрос и `A650_START_HFI_ACK_TIMEOUT`. При дополнительной замене только outer ID на 126 тот же ответ принимается с первого опроса. Для четырёхсловного ACK с точным echo получается та же развилка. Содержимое ответа и число опросов записаны в логе. [Обработчик v0.7](../../a650-v07/src/a650_engine.c#L91) · [Существующий мок](../../a650-v07/tests/mock_a650_hardware.h#L145) · [C-проверка](probe.c) · [Вывод прогона](probe.log)

Bundled GMU, FWT4 journal и FWT4 control имеют разные SHA-256, но во всех трёх образах версия core `0x20010008` и HFI `0x20000001` в DTCM payload. Исторический QCDX ACK и результат C-инъекции являются доказательствами формы пакета и несовместимости парсера с ней. Прямого захвата ответа v0.7 на односоставный START от его unmodified firmware пока нет. [Вывод разбора образов](evidence.log) · [Версии в DTCM](../../../../data/share/drv/linux-ref/xiaomi-elish-r-oss/drivers/gpu/msm/adreno_a6xx_gmu.c#L1023)

## Другие различия и их границы

- **GMU HFI prelude.** В Linux non-legacy пути до START идут performance table, bandwidth table и CORE_FW_START. В Xiaomi тоже есть проверка версии и таблицы DCVS/BW до запуска core. v0.7 делегирует это `prepare_hfi`, а мок возвращает только sequence. В данном дереве нет аппаратного теста, исполняющего prelude, и его реализация должна быть проверена в провайдере. [Linux](../../../../data/share/drv/linux-ref/v6.6/drivers/gpu/drm/msm/adreno/a6xx_hfi.c#L655) · [Xiaomi](../../../../data/share/drv/linux-ref/xiaomi-elish-r-oss/drivers/gpu/msm/kgsl_hfi.c#L721) · [Контракт v0.7](../../a650-v07/src/a650_engine.h#L90) · [Мок](../../a650-v07/tests/mock_a650_hardware.h#L129)
- **Питание и CM3.** Перед отпусканием reset оба референса программируют GMU chip ID через HFI_SFR_ADDR и настраивают питание. Перед этим Linux также запускает RPMh и программирует AHB fence range. В `ProgramCm3` v0.7 эти записи отсутствуют, поэтому вызывающий аппаратный провайдер должен выполнить их до того, как helper отпустит reset. Лог на 4 КиБ и поле `0x1F901` подтверждаются Xiaomi: это размер `LOGMEM_SIZE`, а в `PWR_COL_CP_RESP` восстанавливается log wptr. Различие с 16 КиБ в Linux допустимо, поскольку размер кодируется в `PWR_COL_CP_MSG`. [Linux pre-reset](../../../../data/share/drv/linux-ref/v6.6/drivers/gpu/drm/msm/adreno/a6xx_gmu.c#L745) · [Xiaomi pre-reset](../../../../data/share/drv/linux-ref/xiaomi-elish-r-oss/drivers/gpu/msm/adreno_a6xx_gmu.c#L1120) · [Xiaomi log wptr](../../../../data/share/drv/linux-ref/xiaomi-elish-r-oss/drivers/gpu/msm/adreno_a6xx_gmu.c#L383) · [ProgramCm3](../../a650-v07/src/a650_windows_io.c#L250)
- **SQE и геометрия.** Комплектный SQE `31964` байт, descriptor `016DD112`, Linux-версия `0x112` выше минимума `0x095`. Извлечённый Android SQE имеет `31632`, descriptor `016DD093`, версия `0x093`, поэтому закономерно отвергается валидатором текущего пакета. Восьмисловный ME_INIT совпадает с Linux v6.6; 11 слов в Xiaomi соответствуют другому mask с дополнительным полем режима и адресом power-up reglist. Само различие числа слов не доказывает ошибку текущего SQE. [Сверка образов](evidence.log) · [Linux ME_INIT/SQE](../../../../data/share/drv/linux-ref/v6.6/drivers/gpu/drm/msm/adreno/a6xx_gpu.c#L1022) · [Xiaomi ordinals](../../../../data/share/drv/linux-ref/xiaomi-elish-r-oss/drivers/gpu/msm/adreno_a6xx.c#L699) · [Валидатор](../../a650-v07/src/a650_windows_io.c#L335)

## Запуск проверок

Из `C:\elish-pc`:

```powershell
python -B work/tasks/a650-blindspots/firmware/read-evidence.py
& work/tasks/a650-blindspots/firmware/run-probe.cmd
& work/tasks/a650-blindspots/firmware/run-probe.cmd 'C:\absolute\fixed-copy\src' --fixed
```

Третий вызов предназначен для другой копии с исправленным ACK. Он требует принятия outer ID 10 с совпадающим echo при размерах ACK 3 и 4, сохранения поддержки 126 и отклонения старого echo несовпадающей команды. Базовый запуск и бинарная проверка прошли. Код драйвера и устройство в этом срезе не менялись.
