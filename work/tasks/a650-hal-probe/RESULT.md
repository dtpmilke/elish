# Диагностика HAL для GPU0, 13 декабря 2026

На ПК собран и подписан отдельный ElishHalProbe-20261213.sys. Драйвер на планшет не копировали, службу не создавали. Основной драйвер GPU, управление питанием и MMU не менялись.

## Проверки

- run2.log содержит PASS 12 сценариев, сборку WDK ARM64 /analyze /WX и ApiValidator Universal. Первый запуск остановился на C4459 в имитации устройств. Исправлены имена локальных переменных теста.
- Независимое ревью platformcheck подтвердило соответствие GUID и экземпляров, 14 импортов (imports.log), вызов V2 QueryInputMappings и ограничение буфера в 1024 байта. Замечаний уровней 1 и 2 нет. Уровень 3 — до проверки PDO драйвер открывает все активные интерфейсы трёх классов, включая возможный MMU0. Ошибка открытия делает результат класса неопределённым.
- auth.log подтверждает Valid на ПК. validation.log подтверждает совпадение семи секций PE и 9 синтетических проверок ETW. Совместимость подписи с политикой Windows на планшете пока неизвестна.
- SHA256 probe.c 7329CEB092A6232517528468FC14E8D26AB72DEFB3535FAE12E97770E26D800A
- SHA256 до подписи B3A45AFBBDA250FF40095C9AE0E99E2EEF9731D12269782AB357173F244E2D42
- SHA256 ../../dev/signed/ElishHalProbe-20261213.sys 6777FC56B720EA7542B3C8C5A7A3200A2C61EE665739DBA459721D6A684B70C3

## Временная загрузка

mode.log и boot.log подтверждают Android elish ELISH_SERIAL _a и последующий Fastboot ELISH_SERIAL. Одна команда fastboot boot принята с OKAY. SHA256 Mu-elish-dcvs1-pep12c-soid3-bdfsid.img B635AACA79B5C25D79BF10758851A70A8EB2DB7F74BC019FD1E0731E71D3FEC2. Без прошивки, смены слота, BCD или KD. Ожидаемый возврат в Android при обычной перезагрузке. Разовый допуск использован.

## Интерпретация

При отдельном допуске на тест нужен заранее включённый провайдер Elish.GpuDomainProbe d287ef34-725a-48d0-a175-63bd5292e803, уровень 4, ключевое слово 1. Проверять полный Summary, Input и Complete через validate.py по XML. Успешный старт службы сам по себе не подтверждает получение событий. [QueryInputMappings](https://learn.microsoft.com/en-us/windows-hardware/drivers/ddi/wdm/nc-wdm-iommu_query_input_mappings) проверяет входы PDO. Для MMU1 и PEP0 проверяется только наличие интерфейса. Назначение потока GMU и управление питанием требуют отдельных подтверждений.

Пользователь подтвердил Windows на экране. Старые адреса не ответили. Resolve-DnsName -Name EL -Type A -LlmnrNetbiosOnly -QuickTimeout вернул el.local 192.0.2.1. Штатный клиент со старым профилем отклонил ключ до аутентификации. Предъявленный отпечаток ED25519 совпал с закреплённым в ../clean-install-20261206/desktop-ssh/desktop-check/payload/start-elish-ssh.ps1 строка 75. Проверку хоста не отключали, сохранённые ключи не меняли. См. windows.log.
## 20:32 UTC+4. Проверка Windows с закреплённым ключом текущей установки

Xiaomi Pad 5 Pro, Windows 11 Pro 26H2 ARM64 26300.10248. desktop.log SHA256 A3898EC5518039B7A06D7C369EBFBAB9D93CCB3C236DA926EF7979738C49C6CB. Оба устройства PnP имеют код 0. GPU0 REV_0D1E обслуживает BasicDisplay (Running), MMU1 REV_0002 обслуживает qcsmmu. В pnp.txt SHA256 5760BB7856014904EC14D399C093F83B43FC50758692E8D83AF4B2B2FBA3A561 включены оба точных интерфейса из probe.c. check-pnp.py обратимо восстанавливает русские строки PnP из interfaces-utf8.log. HAL, домены DMA и питание этим не проверены. Следующий критерий — получить полный ETW с результатом QueryInputMappings после отдельного допуска и ревью.
# 2026-12-13 20:39 UTC+4 — a650-hal-probe, разовый тест HAL завершён

Windows 11 Pro 26H2 ARM64 26300.10248, bdfsid, ELISH_SERIAL по ADB и Fastboot этой загрузки, текущая Windows подтверждена по ключу SSH, Xiaomi Pad 5 Pro и времени загрузки 20:22:20. BIOS serial Not Specified. Допуск на один запуск использован. В a650-hal-probe/preflight.log и dry2.log проверки до запуска, независимое ревью halreview после исправления порядка очистки без открытых S1/S2. live.log подтверждает SHA256 SYS 6777FC56B720EA7542B3C8C5A7A3200A2C61EE665739DBA459721D6A684B70C3, START/STOP/DELETE/TRACE_STOP=0, после сверки двух копий REMAINS=0,0,0 и BasicDisplay Running. Без изменения BCD, KD, настроек MMU, питания или перезагрузки.

probe.etl SHA256 0305514B1C4A46329BD78F5A08BC603F8DDEC86EA3A3C05AF81A9D1E21A4043B. stats-live.txt показывает 0 потерь. Get-WinEvent (events.xml) вернул 15003 с сырым EventPayload. tracerpt восстановил имена обоих событий в trace-live.xml 95–126. Сверены payload, Summary/Complete и отрицательный тест усечения в verify-live.log. В decoded.log Gpu0, Mmu1, PepIcb и HalV2 успешны, QueryInputMappings(GPU0) дал 0xC0000002 STATUS_NOT_IMPLEMENTED (WDK 26100 shared/ntstatus.h:2084). Число входов неизвестно. Наличие интерфейсов не подтверждает доступ к питанию.

Следующий шаг на ПК — сопоставить путь MMU1 qcsmmu с доступными документированными средствами получения домена для GMU на этой платформе. Критерий — подтверждённая привязка выделенного потока и законный владелец до отображения памяти. В a650-hal-domain/src/elish_gmu_wdk_map.c:172–174,203–215 этот статус блокирует CreateDevice. Не подставлять SID из модели. Причина отказа и роль IORT не доказаны. Новый запуск на устройстве не согласован.
