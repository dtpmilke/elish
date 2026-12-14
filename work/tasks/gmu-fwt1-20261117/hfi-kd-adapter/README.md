# HFI: реальный KD-адаптер и контроль дедлайна

## HFI1r2 offline update

Use the extension_path and extension_sha256 from manifest.template.json for future runtime pins. The new build writes native/page-aware/hfi_bridge.dll. At verified entry, a zero-byte ERROR_READ_FAULT for the timeout instruction permits hardware setup after checking the resident entry fingerprint and signed disk PAGE opcode. The raw snapshot reports null. A hit requires the live timeout opcode. Hardware acceptance is pending. Older build paths below are historical.


**После HFI1,18.11:** локально исправлены PSModulePath дочернего процесса, escape пути .load и prompt-prefixed ACK/JSON/hit. 59+21+8 тестов PASS; replay реальных сохранённых ответов и ограничения — [hfi1-regression/RESULT.md](hfi1-regression/RESULT.md). Устройство в этой проверке не трогалось. Ниже исходная история подготовки; прежнее ревью предшествует этим изменениям.

Статус: локальная подготовка принята по ревью, аппаратное применение не проверено. В этой задаче не читались C:/kd и состояние планшета, не выполнялись attach, загрузки или команды существующему KD. Локальный запуск новой DbgEng-сессии использовал только искусственный dump.

## Состав

- `native/hfi_bridge.dll`: собранное x64-расширение KD. Выполняет inspect/install/clear через типизированные API DbgEng, а не разбор bl или неподтверждённый ba parser. Size4/access4/DATA/ARM64/flags14, точный адрес и owner проверяются до/после. Enable выполняется последним.
- `host_adapter.py`, `runtime_probe.ps1`: реальная отправка через закреплённые kd-send/kdv3-lib, проверка PID/start/boot/engine/extension, эксклюзивных журналов, exact ACK и nonce JSON по сохранённому интервалу лога. Новая очередь не заменяет существующую FIFO. Break согласуется с ней.
- `deadline.py`: один владелец, deadline90с начинается до construction/inspection/install. По умолчанию с T+60 начинается очистка с резервом30с. Общий cutoff ограничивает все шаги cleanup; устаревшая queued install не должна включить hook. Pending наблюдается только чтением до cutoff, без конкурирующего sender.
- `adapter_cli.py`: validate по умолчанию; любые debugger-действия требуют отдельного `--execute`, runtime manifest и новых journal paths. Нет автоматического g, reboot, rearm, fallback Size или bc*.
- `preset-hfi-entry.kd`: отдельная stop-only entry точка. **Старый preset-hang1.kd автоматически делает g на QCDX-ENTRY и для установки нового hook не подходит.** Старый run-hang8/observe-hang8 не запускать с этим контроллером.

Приватный callback-клиент отслеживает module/session epoch и точный one-shot hit; callbacks исходного CLI не заменяются. DLL закрепляется в процессе KD до его завершения. Изменение epoch отказывает в операции. Host подтверждает CONSUMED только при native hit-owner/PC/w23=0x102, отсутствующем17 и одном точном raw marker после baseline установки. Отсутствие17 само по себе не успех.

## Проверки локально

```text
python -m unittest discover -s work/tasks/gmu-fwt1-20261117/hfi-kd-adapter -p "test_*.py" -v
powershell -NoProfile -ExecutionPolicy Bypass -File work/tasks/gmu-fwt1-20261117/hfi-kd-adapter/native/build.ps1
python work/tasks/gmu-fwt1-20261117/hfi-kd-adapter/adapter_cli.py validate --manifest work/tasks/gmu-fwt1-20261117/hfi-kd-adapter/local-validation.manifest.json
```

Результат:48 Python-тестов PASS,30 native cases PASS, private callback fanout на новом synthetic dump PASS, экспорт реальной DLL отказал неподходящему user dump с breakpoint count0→0. Независимое ревью — REVIEW.md. Подробности native/build/probe — native/README.md. Native DLL SHA256:9ba65d6376927c99c8df47fffa0fd38fabcaec3dd2f4da4c9dcbb0bd752f2851.

`local-validation.manifest.json` использует реальные локальные файлы, но вымышленные runtime PID/boot/base. Он проверяет только артефакты, **не является runtime manifest**. Каталог __hfi_local_validation_not_a_session__ отсутствует и validate его не создаёт. `manifest.template.json` намеренно содержит REQUIRED/0 и не разрешает действия, пока будущий координатор не заполнит проверенные факты текущей сессии.

## Будущий порядок после отдельного аппаратного допуска

Это инструкция подготовки, команды сейчас не выполняются. Одна отдельная fresh debug-загрузка с неизменным p1x, прежними baseline/signature/Start4/backup/serial gates. Prepared entry preset содержит3команды; ожидание prep:ready_no_go/accepted3/rejected0, затем отдельный g до HFI-ENTRY-STOP. Не требовать прежние30/0 и не подключать старый observer, который продолжает entry автоматически.

На entry текущий PC обязан быть module+1335f0. Зафиксировать свежие runtime pins из реального harness/process state; подтвердить SHA всех файлов по MANIFEST.json. `bootstrap --execute` загружает только проверенную DLL и её приватный event observer. Для runtime действий синтаксис CLI: `adapter_cli.py <action> --manifest <реальный.json> --execute --journal-dir <новый абсолютный каталог>`; lifecycle actions также требуют `--ownership-record <новый абсолютный JSON>`. Не копировать synthetic PID/boot из локального примера.

`control` выполняет install и остаётся следить за дедлайном. После подтверждённого installed journal + real_event_baseline и exact native ACK/readback координатор отдельно выполняет g через существующий sender. Контроллер сам CPU не продолжает; если продолжения не произошло до cutoff, снимет собственный hook в entry и вернёт WAIT_RESUME_TIMEOUT_CLEANED. Отдельная g может кратко появиться как Pending: контроллер ждёт только чтением, после неё требует свежие identity/noPending. Никаких иных отправителей/старых observers параллельно.

При точном timeout hit hook должен потребиться; контроллер подтверждает CONSUMED и возвращает HIT_CAPTURE_REQUIRED, оставаясь в break. После этого отдельно выполнять проверенный RAM capture из ../hfi-timeout-local; capture ещё не включён в этот CLI. Без hit к cleanup cutoff — подтверждённый break и снятие только собственного17; CPU остаётся в break до отдельного решения координатора.

Конец любого будущего прогона: подтвердить состояние sender/17, архивировать native/host/ownership/raw intervals и source capture, затем по согласованному runbook Start4/flush/noOverride/noarmed и штатный возврат Android. Здесь этот цикл не запускался.

## Простые дефекты, найденные самостоятельной перепроверкой

1. Старый entry breakpoint содержал g; создан stop-only preset.
2. Сравнение decimal102 в callback заменено на STATUS_TIMEOUT0x102=258; отдельные положительный/отрицательный тесты.
3. Повтор configure_deadline из CLI и supervisor теперь допускается только с идентичными значениями, без продления срока.
4. Отдельная coordinator g больше не обрывает наблюдение лишь из-за краткого Pending. Пока Pending не снят, новые команды не отправляются.

Это дефекты диагностики/интеграции. Причина GPU startup failure ими не доказана; замедление Windows из-за старого насыщенного preset также остаётся гипотезой до аппаратного сравнения.

## Практические ограничения

Локальные тесты не доказывают физическое ARM64 programming, PAGE residency, порядок удаления one-shot относительно callbacks или реальную задержку KD. Зависший нативный DbgEng call не может быть безопасно прерван Python; превышение срока даёт HOLD, а не ложный deadline success. Неполная disabled installation без достаточного ownership/readback остаётся HOLD для явного reconciliation, не очищается вслепую. Потеря epoch/ACK/log continuity также запрещает продолжение и rearm. Подтверждённая поздняя безопасная очистка ограничена5с и сохраняет факт deadline breach.
