# CP-CONTROL1 — один контроль исправленного CP-наблюдателя

Статус: ТОЛЬКО ЛОКАЛЬНАЯ ПОДГОТОВКА, 18.11.2026. Устройство не проверялось. Команды жизненного цикла ниже — проект будущего выполнения координатором, не разрешение и не выполненные действия. Тег `cpctrl1-20261118`; при коллизии файлов выбрать новый тег до начала. Один debug-прогон, без автоматического повтора.

## Вопрос эксперимента

Проходит ли исправленный helper8 preflight на первом HANG/SMMU, устанавливает ли ровно один bp16 и сохраняет ли естественно полученный драйвером CP RB/IB1/IB2 snapshot? Контроль меняет только host-side наблюдатель. Драйвер signed p1x SHA1 `1E2BEA090AA2BFAA3925CDAAE9D50B048A19B931`, UEFI SHA1 `E3A1EA06999B7D56E35F63CF3601C49D9C717968`, firmware, USBoff/DisableExternal4 и сборка Windows26100.4349 — ожидаемая база, требующая будущего подтверждения. Переход arm→temporary boot фиксируется; его длительность не доказывает retention.

Исправление: RVA190a4 = `0x52800037`, `mov w23,#1`. Preflight имеет 14 именованных причин HANG /19 SMMU; условия сохраняют порядок. Старый HANG8-MANIFEST относится к прежнему helper и не является допуском новой версии. Новый инвентарь — `CP-CONTROL1-MANIFEST.json`, только локальные хеши. Не запускать prepare_hang8.py для перегенерации запечатанных файлов и не переписывать старые манифесты.

## Локальные проверки перед будущим допуском

Из C:/elish-pc, без устройства:

```text
python -m unittest discover -s work/tasks/gmu-fwt1-20261117/native-wddm-review -p "test_driver_cp_snapshot*.py" -v
python -m unittest discover -s work/tasks/gmu-fwt1-20261117/native-wddm-review -p test_cp_binary_fingerprints.py -v
pwsh -NoProfile -File work/tasks/gmu-fwt1-20261117/native-wddm-review/driver-cp-snapshot8.ps1 -Mode Install -SourceKind HANG -Tag cpctrl1-20261118 -KdDir C:/elish-pc/__cpctrl1_absent_kd__ -ValidateOnly
pwsh -NoProfile -File work/tasks/gmu-fwt1-20261117/native-wddm-review/driver-cp-snapshot8.ps1 -Mode Install -SourceKind SMMU -Tag cpctrl1-20261118 -KdDir C:/elish-pc/__cpctrl1_absent_kd__ -ValidateOnly
```

Ожидание: 32+4 теста PASS, fingerprint сверяется с SHA256-закреплённым unsigned p1x PE; 18 команд, все проверки CP_OPCODE=52800037, каждый preflight gate имеет уникальную причину. ValidateOnly выдаёт JSON, каталог KdDir остаётся отсутствующим; максимальная команда с резервом ACK <=3900. Эти проверки не оценивают WinDbg на ARM64. Перед выполнением сверить каждый SHA256 нового манифеста и независимо принять точную версию. Предполагаемый preset неизменный `preset-hang1.kd`; будущий реальный prep обязан подтвердить accepted30/rejected0, ready_no_go и ту же загрузку. Иной результат — не продолжать к arm/g.

## Будущий порядок — только после отдельного разрешения устройства

Один координатор владеет KD, serial ELISH_SERIAL, подписью и загрузкой. Сначала подтвердить режим/serial, пригодность сохранённого восстановления и отсутствие живой debug-сессии. Служебная загрузка допустима только как подготовка: strict state должен подтвердить p1x/Valid/Stopped/Start4, отсутствие StartOverride/armed и Guard0. `remote-early1.sh` содержит фиксированный peer; перед использованием подтвердить, что это тот же планшет. Несовпадение базы — остановка, без stage/deploy/исправления базы в этом эксперименте.

Проверенные существующие entry points для будущей процедуры:

```text
bash work/tasks/gmu-fwt1-20261117/remote-early1.sh state
powershell -NoProfile -ExecutionPolicy Bypass -File work/tasks/gmu-fwt1-20261117/run-hang8.ps1 -Tag cpctrl1-20261118
powershell -NoProfile -ExecutionPolicy Bypass -File work/tasks/gmu-fwt1-20261117/arm-boot-fast.ps1 -Tag cpctrl1-20261118
```

Runner запускается в отдельной контролируемой host-сессии после подтверждения real no_debuggee/no pending; он ожидает первый stop до240с и применяет preset без g. Пока он ожидает соединения, координатор запускает arm-boot-fast из другой host-сессии: Start3/flush/BCD readback → точный Android boot_completed → временный известный UEFI. После accepted30/0 observer выполняет отдельный g и ожидает событие до600с. Это две host-сессии одного координатора, не два отправителя KD. Нельзя перезапускать KD живого debug-target. Во время broker никакие сторонние команды KD не посылаются.

## Что снимаем

Первое событие HANG либо SMMU сохраняет source epoch с BootId/module/PC/H/StopKind и SHA. HANG: H1c00, кольца L0/L1/L2 и gpuring, MMU readback, memstore/RPTR/header, allocation-gated HFI queue headers/data и GMU log. SMMU: node0 Event→Adapter→H, faultinfo80B, memstore12B/header16B и core; HANG-only HFI extras здесь не обещаются.

Broker сохраняет текущие таблицы/parent и допустимую adjacent child pair (fallback первые два уникальных explicit IB); 25с/12 PFN-gated страниц, прежние cache/epoch/ACK/ownership проверки. Unsupported shape может дать optional_abort, не доказывая invalid mapping. Никаких speculative FAR walks, новых MMIO или ручного вызова driver helper.

При валидном epoch observer вызывает исправленный helper8 Install с фактическим SourceKind. Успех: PREFLIGHT-END, свободный16, ARM-END и `bl16` с enabled адресом текущий module+190a4, Armed=true. Затем observer снимает12/15 и отдельно g. **Runner после этого заканчивается; CP-watch не автоматизирован, его обязан вести координатор.**

Таймер координатора запускается перед Install; от начала установки до подтверждённого consumption/removal bp16 — максимум90с, включая Capture и cleanup. Очистку начинать с запасом до дедлайна; timeout sender не гарантирует аппаратную длительность. При standalone DRIVER-CP-STATE-STOP и sameBoot/break выполнить:

```text
powershell -NoProfile -ExecutionPolicy Bypass -File work/tasks/gmu-fwt1-20261117/native-wddm-review/driver-cp-snapshot8.ps1 -Mode Capture -SourceKind HANG -Tag cpctrl1-20261118 -KdDir C:/kd
```

Для фактического SMMU epoch заменить HANG на SMMU. Capture остаётся в break: требует ACK/END, сохраняет cp-state38B из SP+78, fresh H1c00 и L02800, метаданные и хеши. Только после проверки — отдельный g. Сопоставить snapshot с исходным fence/root и свежим L0: callback мог прийти после reset, это отдельная классификация. IB base/remaining не выдавать за точную retired инструкцию или атомарный CPU/GPU snapshot.

## Критерии результата

- Полный успех наблюдателя: подтверждённый preflight/armed bp16 → естественный190a4 stop → полный CP snapshot/ACK/END/hash → hook consumed/cleared → завершение с подтверждённым Start4/flush и Android. Это не приёмка стабильного GPU.
- Частичный результат: именованная причина preflight (например D_OWNER, D_VTABLE, CP_OPCODE) с ACK; либо установленный observer без natural hit за90с; либо guard-failure после one-shot. Фиксировать точную причину/исход и очистить hook; без обхода guard, rearm или повторной загрузки.
- Отдельные ограниченные исходы: core-only SMMU без epoch — observer явно пропущен; ранний startup GX-timeout — CP путь недостижим; Event=none за600с — нет целевого события. Сохранить имеющееся и завершить этот единственный прогон. Не ставить неподготовленный PAGE breakpoint ради failed-wait capture.
- Неопределённый sender/epoch/Boot, отсутствие ACK/END, pending/HOLD — остановка дальнейших команд. Не слать g/cleanup/retry до выяснения фактического состояния единственным владельцем.

## Остановка и откат

Пока CPU доступен, штатный `remote-early1.sh cancel` должен подтвердить Start4/flush/noOverride и снятие armed. Не останавливать работающий драйвер принудительно. В пределах90с обязательно получить CP capture либо confirmed break, `bl`, снять16 только если он присутствует, подтвердить ACK, затем отдельный g. При preflight refusal observer сам не продолжает: координатор сверяет реальный sender и `bl`, устраняет только остаточные перехваты. Перед концом снять все принадлежащие этому прогону breakpoints, сохранить ACK; отсутствие orphan hook обязательно.

Архивировать один раз после CP-фазы в work/runs/cpctrl1-20261118-* : raw KD с текущей загрузкой, source/arm/capture JSON, все send JSON и точные interval TXT, broker manifest/pages/children, хеши, bl до/после, arm/boot/cancel/end evidence. Физическую панель осмотреть отдельно: изображение/чёрный экран/артефакты записать со временем после gpu-arm; без осмотра вывод о панели не делать.

Штатный конец: `bash work/tasks/gmu-fwt1-20261117/remote-early1.sh end` (повторяет Cancel, затем normal reboot); подтвердить Android ELISH_SERIAL boot_completed=1 и KD no_debuggee/no pending. Если shutdown завис — только ограниченный захват состояния; аварийный reset допустим в будущем исключительно при подтверждённом Start4/flush, разрешённом recovery и отсутствии pending transport. Не считать reset чистым выключением.

Драйвер не меняется, поэтому откат бинарника не требуется: цель отката — Start4/noOverride/noarmed, снятые hooks, Android. Если Start4/flush не подтверждается, завершение не объявлять безопасным и не повторять boot; восстановление базы вынести в отдельную процедуру. Host-helper можно вернуть по сохранённой исторической версии только как локальный откат диагностики; новый manifest от этого станет недействителен.
