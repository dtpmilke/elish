# elishwav.sys — WaveRT-аудиодрайвер Xiaomi Pad 5 Pro (elish, SM8250, Windows 11 ARM64)

Драйвер садится на `ACPI\ELSH3541` вместо `elishaud` и даёт Windows конечную точку «Динамики»:
любой звук системы идёт по проверенному пути **audiodg → WaveRT → GLINK/APR → ADSP (ASM→ADM→AFE) → TERT TDM → 8× CS35L41**.

Весь протокол (GLINK, APR, AFE этап 1a, усилители, SMMU, ASM/ADM) взят из `share/src/elishaud`
(проверен на железе 2026-11-02) — файлы скопированы, логика не переписывалась. Новое: оболочка PortCls
(Wave + Topology), «насос» потока из буфера WaveRT в ADSP, громкость/mute на усилителях, отчёт в реестре.

## 1. Файлы

| Файл | Что внутри |
|---|---|
| `adapter.cpp` | DriverEntry (WdfDriverCreate + `WdfDriverInitNoDispatchOverride` → PcInitializeAdapterDriver), AddDevice (PcAddAdapterDevice), StartDevice (WdfDeviceMiniportCreate, I2C Connection ID, PlatStart, подустройства, PcRegisterPhysicalConnection), перехват IRP_MJ_PNP, DriverUnload (+WdfDriverMiniportUnload), operator new/delete |
| `minwave.cpp` | IMiniportWaveRT + IMiniportWaveRTStream (pull-режим), описание фильтра Wave, KSPROPERTY_PIN_PROPOSEDATAFORMAT |
| `mintopo.cpp` | IMiniportTopology: мост → громкость → mute → «Динамики», KSPROPERTY_JACK_DESCRIPTION |
| `common.h` | общие заголовки C++, номера пинов/узлов, ElwGuid (constexpr GUID без CRT-инициализаторов) |
| `plat.h` / `plat.c` | платформа (C): потоки Worker/VolWorker, bring-up, сессия ASM/ADM, кольцо ADSP, позиция, громкость, отчёт |
| `glink_client.h`, `apr_msgs.h`, `aud_pkts.h`, `cs35l41_regs.h`, `amp.h`, `smmu.h` | копии из elishaud без изменений (amp.h/smmu.h работают с нашим типом через `typedef ELISH_PLAT ELISHAUD_CTX`) |
| `dsp.h`, `dspcore.h`, `fwblob.h`, `cs35l41_fw.c/.h`, `cs35l41_dsp_seq.h` | этап 3: DSP защиты в усилителях (§9) |
| `build.sh` | clang-cl + lld-link в lima-ВМ, подпись osslsigncode (`~/nvtbb-cert2` внутри ВМ) |
| `elishwav.sys` | собранный подписанный драйвер (копия из `~/elishwav-out` ВМ) |

Сборка (0 ошибок, 0 предупреждений при /W4):
```
LIMA_HOME=/Volumes/elishbuild/lima limactl shell mu bash -lc 'cd /Volumes/elishbuild/share/src/elishwav && OUT=~/elishwav-out ./build.sh'
```
Линкуются: wdfdriverentry.lib, wdfldr.lib, portcls.lib, ks.lib, libcntpr.lib, ntoskrnl.lib, hal.lib,
bufferoverflowfastfailk.lib (как у elishaud; заглушки stubs.c не понадобились). Импорт: portcls.sys, ntoskrnl.exe, HAL.dll, WDFLDR.SYS.

## 2. Что ожидает INF (согласовано с INF-агентом)

- Сервис `elishwav`, бинарник `elishwav.sys`, HW ID `ACPI\ELSH3541`, KMDF `KmdfLibraryVersion = 1.17`.
- `PcRegisterSubdevice`: ровно **`L"Wave"`** и **`L"Topology"`** (= `KSNAME_Wave`/`KSNAME_Topology` в INF).
- Wave: категории KSCATEGORY_AUDIO, KSCATEGORY_RENDER, KSCATEGORY_REALTIME.
  Пин 0 — рендер-синк (PCM 48000/16/2, WAVEFORMATEX/EXTENSIBLE), пин 1 — мост наружу.
- Topology: категории KSCATEGORY_AUDIO, KSCATEGORY_TOPOLOGY. Пин 0 — мост от Wave, пин 1 — выход,
  `Category = KSNODETYPE_SPEAKER`, **`Name = {6928C741-44ED-4D1D-B22C-988E25991632}`** (MediaCategories в INF → «Динамики elish»).
  Узлы: 0 — KSNODETYPE_VOLUME (KSAUDFNAME_MASTER_VOLUME), 1 — KSNODETYPE_MUTE.
- Физическая связь: Wave пин 1 → Topology пин 0.
- **Pull-режим**: поток реализует только IMiniportWaveRTStream (позиция через GetPosition), без
  IMiniportWaveRTStreamNotification. Строку `PKEY_AudioEndpoint_Supports_EventDriven_Mode` в INF **не раскомментировать**.
- INF может (не обязан) задать формат движка 48 кГц/16 бит/2 канала; другой формат драйвер не примет.

## 3. Архитектура

```
 audiodg ──пишет──► буфер WaveRT (AllocateContiguousPagesForMdl <4 ГБ, MmCached; запасной путь AllocatePagesForMdl)
                         │  GetPosition / тик Worker: всё, что позиция «прошла», копируется (32-бит, выровненно)
                         ▼
                    кольцо ADSP 32 КБ (MmAllocateContiguousNodeMemory <4 ГБ, NOCACHE; ASM mmap один раз, lsw=PA, msw=1)
                         │  Worker: WRITE_V2 на каждый собранный период (L байт); слот свободен после WRITE_DONE
                         ▼
                    ASM сессия 1 → ADM COPP (NULL_COPP) → AFE 0x9020 → TDM (8×32, 12.288 МГц) → CS35L41 ×8
```

### Потоки и IRQL
- **Worker** (системный поток, PASSIVE; при открытой сессии приоритет LOW_REALTIME+4) — единственный, кто делает GLINK Tx:
  bring-up, открытие/закрытие сессии, тики (раз в период): догнать позицию, подстроить очередь, отправить периоды.
- **VolWorker** — запись AMP_DIG_VOL_CTRL усилителей по изменению громкости/mute (I2C через SPB, PASSIVE, под KMUTEX AmpLock).
- **Callback'и GLINK** (DISPATCH): копия ответа по token, счётчики WRITE_DONE/RX_UNDERFLOW, rx_done, KeSetEvent.
- **PortCls** вызывает SetState/AllocateAudioBuffer на PASSIVE, GetPosition — до DISPATCH; общая часть защищена KSPIN_LOCK.

### Bring-up (один раз при StartDevice, в Worker; значения Stage)
| Stage | Шаг |
|---|---|
| 1 / 2 | ждём `\Device\GLINK` (до 120 с) / получен интерфейс |
| 3 / 4 / 5 | линк lpass UP / канал `apr_audio_svc` открыт / 20 rx-intent |
| 10 / 11 | AVCS ready / версии API |
| 12–18 | пины TLMM, CLOCK_SET, GROUP_TDM_CONFIG, GROUP_ENABLE, PORT TDM_CONFIG, SLOT_MAPPING, DEVICE_START |
| 19 | усилители: все 8 (AmpMask), громкость текущая по каналу, AMP_GAIN 0, SP_FRAME_RX_SLOT по исправленной `elish_amps` |
| 30 / 31 | правило SMMU SID 0x1801 / кольцо + ASM SHARED_MEM_MAP (MapHandle) |
| **40** | платформа готова, ждём RUN |
| 41 / 42 / 43 / 49 | сессия открыта (RUN) / сессия закрыта / WRITE не ушёл — сессия переоткрывается / ошибка открытия сессии |

Ошибки bring-up не валят старт устройства: эндпоинт появится, позиция идёт, данные выбрасываются (`StrDiscarded`), причина — в Stage/R_*.

### Сессия
- RUN (Buf есть, платформа готова, сессия закрыта) → ASM OPEN_WRITE_V3 (16 бит, POPP NONE) → ADM DEVICE_OPEN_V5 → MATRIX_MAP →
  MEDIA_FMT_UPDATE_V2 (16/2/48к) → RUN_V2 → в кольцо Q периодов тишины → WRITE_V2. Разрешение таймера 1 мс на время сессии.
- PAUSE: позиция заморожена, сессия **держится** до `PauseKeepMs` (10 с) и кормится тишиной — повторный RUN мгновенный
  (при возврате очередь доливается тишиной до Q). STOP / закрытие пина / пауза дольше 10 с → ASM STREAM_CLOSE + ADM DEVICE_CLOSE.
- ASM mmap кольца — один на всё время работы платформы; SHARED_MEM_UNMAP — при останове платформы (PnP STOP/REMOVE),
  там же AmpsDown и AFE DEVICE_STOP / группа / клок (как AfeTeardown в elishaud).

## 4. Позиция и почему копия, а не zero-copy

ADSP читает буфер WRITE_V2 когда-то между отправкой и WRITE_DONE и держит в очереди несколько периодов. Если отдавать ADSP
прямо буфер WaveRT, отправлять период можно только когда audiodg его уже записал, а audiodg пишет лишь немного впереди
отчитанной позиции. Чтобы ADSP не голодал, очередь должна быть 30–40 мс; значит, либо позиция должна убегать вперёд на
длину очереди (тогда audiodg перезаписывает ещё не прочитанные ADSP данные), либо период уходит раньше, чем записан.
Надёжного контракта на опережение записи у pull-режима нет.

Поэтому семантика как у SysVad: **позиция = часы** (QPC от RUN, байты = время × 192000), а всё, что позиция прошла,
считается потреблённым и в этот момент копируется в отдельное кольцо ADSP. audiodg обязан записать данные раньше, чем их
пройдёт позиция (это обычный контракт WaveRT), и свободно перезаписывает всё, что за позицией. Копия — 192 КБ/с, ничтожно.
Буфер WaveRT всё равно выделяется непрерывным < 4 ГБ (как просили), но его PA сейчас не используется.

Согласование часов с ADSP (у ADSP свой такт AFE): заполнение очереди `infl` = записано в кольцо − WRITE_DONE.
- `held < L` (у ADSP меньше периода) → вставить период тишины (`StrSilenceIns`), иначе будет underflow;
- `infl < (Q−1)·L` → часы вперёд на TrimUs (50 мкс за тик = 0.5 %), `infl > (Q+1)·L` → назад (`StrTrimUp/Down`).
Позиция монотонна (берётся Pos, который только растёт). PlayOffset = WriteOffset = Pos mod размер буфера.
GetHWLatency: FifoSize = Q·L (очередь ADSP). Размер буфера WaveRT: запрошенный, не меньше 4 периодов, не больше 1 с.

Задержка вывода ≈ Q·L + конвейер ADSP ≈ 40 мс + несколько мс при настройках по умолчанию.

## 5. Громкость и mute

Узел громкости — KSPROPERTY_AUDIO_VOLUMELEVEL по каналам (MULTICHANNEL), диапазон **−64…−6 дБ**, шаг 0.5 дБ,
по умолчанию **−20 дБ**; потолок −6 дБ проверяется дважды (PlatSetVolume и VolReg) — твитеры работают без DSP-кроссовера.
Канал 0 (левый) → T* (RX1 = слот 0), канал 1 (правый) → B* (слот 1), по `elish_amps[i].stage1_rx1`.
Запись: AMP_DIG_VOL_CTRL (маска PCM_VOL|SFT_RAMP, рампа 4 мс), mute = код 0x4CF. AMP_GAIN = 0 (0.5 дБ) не меняется.
Mute общий: SET на любой канал глушит оба (на случай, если стек шлёт mute только для канала 0).
Значение запоминается сразу, I2C — асинхронно в VolWorker (только если усилитель включён и значение изменилось).
Пока идёт bring-up, изменения копятся и применяются после включения усилителей.

## 6. Device Parameters

`HKLM\SYSTEM\CurrentControlSet\Enum\ACPI\ELSH3541\0\Device Parameters` (как у elishaud).

**Настройки (читаются при старте платформы, менять → disable/enable устройства):**
| Значение | По умолчанию | Смысл |
|---|---|---|
| AmpMask | 0xFF | какие усилители включать (бит = BRH BLH BRL BLL TRH TLH TLL TRL) |
| PeriodMs | 10 | период WRITE_V2, 5…20 |
| QueuePeriods | 4 | целевая очередь ADSP, 2…6 |
| TrimUs | 50 | шаг подстройки часов за тик |
| PauseKeepMs | 10000 | сколько держать сессию в PAUSE |
| ReportMs | 1000 | период записи Str* при открытой сессии; 0 = только при закрытии (для повседневной работы — меньше записи в реестр) |

**Отчёт:**
- `Stage`, `DrvVersion` (0x00010000), `CfgPeriodMs`, `CfgQueue`;
- bring-up — как у elishaud: `GlinkIfStatus`, `GlinkErrLink/Open/Intent`, `AvcsState`, `R_FwkVer`, `FwkVersion`, `AfeApi`,
  `PinStatus/PinsBefore/PinsAfter`, `R_ClockSet`, `R_GroupCfg`, `R_GroupEnable`, `R_PortTdmCfg`, `R_SlotMap`, `SlotMapVer`, `R_DevStart`,
  `AmpConn`, `Amp<XXX>_{BootPolls,OtpId,DevIdOtp,OtpOps,PupPolls,IoErr,Result,Pre,Post}`, `AmpUpMask`, `AmpOnMask`,
  `SmmuRule`, `SmmuScr0`, `SmmuCb`, `SmmuS2cr`, `SmmuSmr`, `SmmuGfsr`, `RingPa`, `RingSlots`, `R_AsmMmap`, `MapHandle`,
  `RxCount`, `EvtCount`, `ChState`, `Rx00…Rx11`;
- сессия: `SessRuns`, `SessErr`, `R_AsmOpen`, `R_AdmOpen`, `R_AdmOpenSt`, `R_AdmOpenOp`, `CoppId`, `R_AdmMap`, `R_AsmFmt`, `R_AsmRun`,
  `R_AsmClose`, `R_AdmClose` (R_* = статус ADSP, 0 = EOK; 0xEEEE0001/2/3/4 — tx не ушёл / нет tx_done / нет ответа / кривой ответ);
- поток (раз в ReportMs при открытой сессии и при закрытии): `StrSubmitted`, `StrWrDone`, `StrWrErr`, `StrWrStatus`, `StrUnderflow`
  (события ADSP RX_UNDERFLOW), `StrSilenceIns`, `StrTrimUp`, `StrTrimDown`, `StrDropped` (байт не влезло в кольцо), `StrDiscarded`
  (байт выброшено без сессии), `StrPostErr`, `StrHeldMin/Max` (байт у ADSP по тикам), `StrPos`, `StrTicks`, `StrBufSize`;
- после закрытия сессии: `SmmuGfsrAfter`, `SmmuGfsynr0/1`, `SmmuCbFsr`;
- громкость: `VolWrites`, `VolErr`, `VolRegL`, `VolRegR` (код AMP_DIG_VOL_CTRL; −20 дБ = 0xBB04, −6 дБ = 0xBE84, mute = 0xA67C).

## 7. План проверки на железе (для основного сеанса)

0. `shasum elishwav.sys` — сверить с отчётом. Пакет INF/CAT собирает `~/Documents/xe/elish-audio/inf/make_pkg.sh`.
1. Установка: заменить elishaud на ACPI\ELSH3541 пакетом elishwav (pnputil /add-driver … /install, при необходимости
   удалить пакет elishaud: `pnputil /delete-driver oemNN.inf /uninstall`), **перезагрузить** (так elishaud корректно
   погасит AFE/усилители, а elishwav поднимет всё с нуля).
2. Через 10–30 с после загрузки: устройство без ошибки (`pnputil /enum-devices /instanceid "ACPI\ELSH3541\0"` — Started),
   `Stage = 40`, все `R_*` bring-up = 0, `AmpUpMask = 0xFF`, `SmmuRule` < 0x1000, `MapHandle` ≠ 0.
   Если устройство в Code 10 — StartDevice вернул ошибку (вероятнее всего Port Init/PcRegisterSubdevice, см. §8).
3. Эндпоинт: `mmsys.cpl` → «Воспроизведение» → «Динамики elish», сделать по умолчанию. Формат в «Дополнительно» — 16 бит 48000 Гц.
4. Короткий звук (`[Media.SoundPlayer]::new('C:\Windows\Media\Windows Notify System Generic.wav').PlaySync()`): во время
   звучания `Stage = 41`, `R_AsmOpen…R_AsmRun = 0`; `SessRuns` растёт.
5. Длинный звук 30–60 с (wav/музыка): `StrWrDone` растёт ≈ 100/с (PeriodMs 10), `StrUnderflow` = 0 (допустимо 1–2 на старте),
   `StrSilenceIns` — единицы (старт), `StrDropped = 0`, `StrHeldMin ≥ 1920`, `StrTrimUp/Down` растут медленно (< 1/с), `StrPostErr = 0`.
   На слух: без треска; кнопка «Проверка» в свойствах динамиков — левый = T* (слева в альбоме, USB справа), правый = B*.
6. Громкость: ползунок 0…100 % — `VolWrites` растёт, `VolRegL/R` меняются, на 100 % = 0xBE84 (−6 дБ), не громче;
   mute — 0xA67C. `VolErr = 0`.
7. Пауза: остановить звук; через ~10 с `Stage = 42`, `SmmuGfsrAfter = 0`, `SmmuCbFsr = 0`. Повторный старт — звук сразу.
8. 10 минут видео (YouTube): нет рассинхрона губ, `StrUnderflow` не растёт, `StrDropped = 0`.
9. `pnputil /disable-device` + `/enable-device` на ACPI\ELSH3541\0: без BSOD, Stage проходит заново до 40, звук снова есть.
10. Если трещит: `QueuePeriods = 6` или `PeriodMs = 20` (disable/enable), повторить п. 5 и сравнить счётчики.

## 8. Не проверено / риски

Сделано внешнее ревью кода (только чтение); исправлено: `operator new … noexcept` (без него clang
выбрасывал проверку на NULL — проверено в дизассемблере, теперь `cbz x0`), закрытие GLINK по событию, ограничение
WRITE_DONE числом отправленных, беззнаковый RxCount, общий mute, настраиваемая частота отчёта.


- **Ничего не запускалось на железе**: проверена только сборка (0 предупреждений) и состав импорта.
- `GetDeviceDescription` (Master/ScatterGather, PCIBus, как SysVad): если WaveRT-порт не получит DMA-адаптер для ACPI PDO,
  `Port->Init` подустройства Wave упадёт → Code 10. Тогда смотреть код возврата StartDevice (нужен отладочный вывод) и пробовать другой InterfaceType.
- STOP_DEVICE (ребаланс): StartDevice заново регистрирует "Wave"/"Topology"; что PortCls снимает старые при STOP — не проверено.
- Pull-режим + «копия за позицией» корректны по контракту WaveRT, но поведение audiodg с нашими часами (подстройка ±0.5 %) на железе не видели.
- При старте из STOP первые ~10–50 мс звука (время открытия сессии) выбрасываются; из PAUSE (< 10 с) — нет.
- Учёт слотов: завершённые = min(WRITE_DONE, отправлено); неудачный WRITE (нет tx_done) → сессия закрывается и
  переоткрывается (Stage 43). Лишний WRITE_DONE от прошлой сессии (не наблюдался) может дать один щелчок.
- Закрытие канала GLINK ждётся по событию LOCAL_DISCONNECTED до 2 с; если не подтвердилось — память платформы
  намеренно не освобождается (утечка вместо use-after-free), но выгрузка образа при живом канале всё равно опасна.
- Если ADSP не отвечает, PlatStop на PnP-потоке может висеть до ~20 с (таймауты AprCmd в teardown).
- Нет IAdapterPowerManagement и обработки GLINK_REMOTE_DISCONNECTED (SSR ADSP): после перезапуска ADSP или D3 с _PS3,
  трогающим усилители, звук пропадёт до disable/enable устройства.
- Усилители включены всё время работы драйвера (тишина по TDM), управления питанием (D-states), подавления щелчков, SSR ADSP нет.
- Только 16 бит/2 канала/48 кГц (24-в-32 не делал: нужен формат PCM v3+ в ASM и другой KSDATARANGE).
- Уровни громкости: диапазон −64…−6 дБ выбран без замеров; кривая ползунка Windows на нём не проверена.

## 9. Этап 3: DSP защиты Cirrus в усилителях (DrvVersion 0x00010300)

Полное описание, параметры и план проверки — `~/Documents/xe/elish-audio/cs35l41-dsp/STAGE3_REPORT.md`.
Кратко:
- **Выключено по умолчанию** (`DspEnable = 0`). Тогда путь ровно прежний: этап 1, −20 дБ по умолчанию, потолок −6 дБ, AMP_GAIN 0.
- Новые файлы: `dsp.h` (I2C burst, загрузка, проверки, mailbox, монитор), `dspcore.h` (логика без WDK + R0),
  `fwblob.h` (встроенные spk-prot.wmfw + 8 тюнингов, генерирует `tools/mkfwblob.py`), `cs35l41_fw.c/.h`, `cs35l41_dsp_seq.h`
  (копии из `elish-audio/cs35l41-dsp`), `tools/dsptest.c` (хостовый тест с эмуляцией памяти HALO).
  `amp.h`, `cs35l41_regs.h` не менялись. Резервная копия до этапа 3 — `../elishwav.pre-dsp/`.
- Режим усилителя `AmpMode`: OFF / STAGE1 / DSP / MUTED. Громкость считается по усилителю (`VolRegAmp`): STAGE1 — как раньше
  (потолок −6 дБ), DSP — потолок `−DspVolCeilAttDb` (не выше 0 дБ), MUTED — mute. Потолок узла громкости Windows
  (`PlatGetVolumeMaxDb`) = −6 дБ без DSP, `−DspVolCeilAttDb` с DSP.
- Отказ DSP: твитер выключается (не получает полосу без кроссовера), вуфер — путь этапа 1. Монитор (VolWorker, `DspMonMs`)
  при остановке heartbeat / CSPL_STATE = ERROR / MPU VIO выключает твитер и глушит вуфер.
- Раскладка `Dsp<PFX>_Mon` (REG_BINARY, 24 × ULONG): IRQ1_STATUS1..4, MBOX_2, CSPL_STATE, CSPL_ERRORNO, CSPL_TEMPERATURE,
  HALO_HEARTBEAT, BDLOG_MAX_TEMP, BDLOG_MAX_EXC, BDLOG_OVER_TEMP_COUNT, BDLOG_OVER_EXC_COUNT, BDLOG_ABNORMAL_MUTE,
  BDLOG_VMON_LOW_FLAG, CAL_R_SELECTED, SPK_OUTPUT_POWER, ATTENUATION, MPU XM/YM/PM VIO, CTRL_OVRRIDE, AMP_GAIN_CTRL,
  AMP_DIG_VOL_CTRL. Значения DSP — 24 бита в младших разрядах.
- Хостовый тест: `clang -std=c99 -Wall -Wextra -Wno-unused-function -Wno-unused-const-variable -O1 -I. -o /tmp/dsptest tools/dsptest.c cs35l41_fw.c && /tmp/dsptest`.

### 9.6. Диагностика «DSP работает, звука нет» (DrvVersion 0x00010301)

Подробности и план проверки — `STAGE3_REPORT.md`, раздел «Итерация 2 (этап 3б)». Поведение по умолчанию не изменилось,
кроме трёх мест: RX3/RX4 = VMON/IMON пишутся явно (раньше брались из сброса, значения те же);
по умолчанию `DspVerify = 3` (добавлена сверка PM, только диагностика); монитор после чтения обнуляет
BDLOG_MAX_EXC, BDLOG_VMON_LOW_FLAG и IRQ1_STATUS2..4 (выключается `DspDiag`).
- Пробы (реестр, по умолчанию выключены): `DspDacSrc` 0 = DSPTX1, 1 = ASPRX1 мимо DSP, 2 = DSPTX2
  (1 и 2 — только вуферы); `DspAspTx = 1` — ASPTX1 ← DSPTX1 в свой слот у BRH/BRL/TLH/TLL, как Android «ASPTX Ref»;
  `DspNoiseGate = 0` — NG_CFG = 0x33 (как этап 1) вместо 16245; `DspFsMon = 1` — TST_FS_MON0 = 0x24010 и
  SP_RATE_CTRL = 0x33, как AL.
- `DspDiag` (по умолчанию 7): бит0 — `Dsp<PFX>_Route`/`FwSt` на каждом тике монитора; бит1 — сброс
  BDLOG_MAX_EXC/VMON_LOW_FLAG после чтения; бит2 — сброс IRQ1_STATUS2..4 после чтения.
- `Dsp<PFX>_Route0`/`FwSt0` — снимок на шаге I (до потока); `Dsp<PFX>_Route`/`FwSt` — последний тик монитора.
  Раскладки — массивы `DspRouteRegs` (83 регистра: источники ЦАП/ASPTX/DSP RX1..8/NGATE, частоты DSP RX/TX 1..8,
  такты и FS-монитор, ASP, питание, AMP_OUT_MUTE, громкость, VI/NG/VPBR, буст, RAW IRQ, CCM/STRMARB/WDT/SCRATCH, DIE_STS)
  и `DspFwRegs` (46 значений: заголовок 0x400A4, CSPL, CAL, DIAG, RTLOG, BDLOG, EVENT_LOGGER, MBOX) в `dsp.h`.
- Индикатор уровня (на каждом тике): `Dsp<PFX>_ExcTick`/`ExcMax`, `PwrTick`/`PwrMax`/`PwrNzTicks`, `VmonLowTicks`, `TempChg`.

### 9.7. «Сырой дамп» регистров (DrvVersion 0x00010302)

Подробности — `STAGE3_REPORT.md`, «Итерация 3». `DspRawDump = 1` (по умолчанию 0; только при `DspEnable = 1`): `VolWorker` просыпается
каждые ≤ 250 мс и вызывает `DspRawTick` (dsp.h): `Dsp<PFX>_RawIdle` — один раз по тишине, `Dsp<PFX>_Raw0` — сразу после старта потока,
`Dsp<PFX>_Raw` — через `DspRawDelayMs` (2000). Значения — REG_BINARY, пары ULONG {адрес, значение}, 633 регистра (`rawlist.h`, генерирует
`elish-audio/cs35l41-dsp/tools/gen_rawlist.py` из K81 `cs35l41_readable_reg()`; без памяти DSP), `0xDEADBEEF` = не прочиталось.
Только чтение; при `DspRawDump = 0` ветка `VolWorker` та же, что раньше. Сравнение с Android — `tools/rawdiff.py` (там же).
