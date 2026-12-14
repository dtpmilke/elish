# 2026-12-13 22:53 UTC+4 — a650-board-link, ПК

В work/tasks/a650-board-link второй .\run.ps1 завершился с кодом 0. RESULT.md и pt-run.log:16–37 подтверждают четыре прогона модели MMU1 с прямым v5 и входом платы, отказ без неблокирующего REMOVE. tests-run.log:66,180,647 содержит проверки CX и HFI. build-run.log и extension-run.log:14 подтверждают WDK ARM64 и проверку расширения. render-only-arm64/out/ElishGpu0Lower.map:104–108 и stack-run.log:46–49 подтверждают включение PnP платы в SYS. В 84 архивных SYS литералы обоих интерфейсов не найдены. Следующий шаг — реализовать поставщика ресурсов с подтверждением APSS/DDR до DMA и привязкой MMU1. Без планшета, подписи и установки.

- ElishGpu0Lower.sys SHA256 69C059BEDA9154164DDBCE0787419267FF741A2F1C28E5A407DCA2720AD582C8
- ElishA650Render.sys SHA256 E2DDDA3F17EB921140B255464680D5A15036EC8E7395BEA4355AB62A8DC6A525
- ElishPlatformOwner.lib SHA256 872A7C2AAC612B507DDCA06C42A381FE4C71F8FC803B2A7AA8BDF23A914500DD

# 2026-12-13 22:45 UTC+4 — a650-arc, ПК

a650-arc/RESULT.md, arc.log:41–48, tests-run.log:66–68,137,180,184,570,648,761, build-run.log:178, stack-run.log:48–50. .\run.ps1 прошёл. В режиме BIN1 модель формирует все шесть команд, GX 1 и BW 0, отказ старого runtime v11 и проверка CX. Только парная сборка v12. Без доступа к планшету, подписи и установки. Реальный bin и прошивка не подтверждены. Следующий критерий — владелец общей очереди APSS в Windows, подтверждённая выдача DDR и питания до DMA, подключение вызова ElishBoardPnpLocked в SYS. Снимок топологии в a650-pep-matrix/RESULT.md. Ускорение не проверено.

ElishPlatformOwner.lib F8E5A7A0AF508FBE345585EE4131FCD2C7CA625A0189C66F5DEE30901C8B5652
ElishA650Render.sys 9F3D974E2E957F379BD7935CB9D88A1BC25800AEE336202E95C6EA3749639EFC
ElishGpu0Lower.sys 3A7BA36244CF4737023EF8AFEFB1640D7A319A36C93D3A7C386C2950C67A785E
elish_arc.h F85FB8DD94C44503442508E1B11E4A5CF8A0814B50BB40BBDC3962A9BE7CA2D6

# 2026-12-13 22:31 UTC+4 — a650-host-ddr и a650-pep-matrix, ПК

a650-pep-matrix/run.log и control.log. Среди 66 распознанных вариантов PEP все совпали с участниками маршрута DDR по именам и ни один полностью не совпал с путём конфигурации GPU. Аварийный A003 включал SH5 и CO3. a650-host-ddr/RESULT.md, tests-run.log:66,180,217,566,757, build-run.log и stack-run.log. .\run.ps1 прошёл, добавлена генерация A003 по статическому профилю Linux A650 при удержании DDR, ревью без S1/S2. Режим выбран только моделью. Далее нужны реальный источник общих запросов APSS и подтверждений в PnP, совместимость остальных команд GMU и подтверждение DDR до DMA. Без установки и планшета.

ElishPlatformOwner.lib 0A64C750B3FC3BBC53A32930E0654A1E9A4556A16E157916084A73B6C46B96E8
ElishA650Render.sys BE7D4F5903EC32D1591753F3D03A391AD34249B60D429371B2B532F02DA84C6A
ElishGpu0Lower.sys 712807C701FCE91CDFC5B5F52075ADE17601D5457D4075F2A89BA770E62C5151

# 2026-12-13 22:20 UTC+4 — a650-gpu0-extension, ПК

a650-gpu0-extension/RESULT.md, tests-run.log:588, mmu1-run.log:9, build-run.log и extension-run.log. Полный повтор .\run.ps1 успешен. Extension INF 0.7.49 добавляет только фильтр, проверены отказ MMU1 и очистка после смены IRQ. S2 AddDevice остаётся. Совпадение Hardware IDs и BasicDisplay на устройстве не проверены. Без подписи и установки. Следующий шаг — подтвердить реального владельца общей очереди APSS и подтверждений DDR, подключить ElishBoardResources к PnP, проверить grant и PT в SYS. См. gpu0-trial-20261213/end-to-end/windows-pep-icb/RESULT.md и a650-pep-ddr30/verified.log.

elishgpu0extension.cat 6684C638F06051FCFC141EF49F59C43A4EAD7AB7A310E7A3D7EBA61689B24369
ElishGpu0Extension.inf B80705494ED572B2CBFFE219CD8C15986C8C78B342AE0DD36AC359C8CB8E28D2
ElishGpu0Lower.sys E24FAB31825B53B220E79EE5B92A3EAB9F6B85367CBD2F901E868B488AEC3628

# 2026-12-13 22:14 UTC+4 — a650-board-pnp, ПК

a650-board-pnp/RESULT.md, before.log:15, pt-run.log:26–29, tests-run.log:560,750, build-run.log, stack-run.log. Повторный .\run.ps1 прошёл. S1 старой ссылки закрыт по повторному ревью. START после освобождения и запрет новых acquire/pin/map после STOP проверены моделью. Далее нужен вызывающий драйвер с реальными ElishBoardResources для питания и MMU1. Критерий — путь PnP до grant и PT в загружаемом SYS без вытеснения BasicDisplay. См. gpu0-trial-20261213/end-to-end/host-rpmh/RESULT.md и a650-hal-probe/RESULT.md. Только ПК, без подписи и установки.

ElishPlatformOwner.lib DC1FD52661EFB308F464B853F6414BF321773BD4F83C43910DB801A1E2BC4031
ElishA650Render.sys E89CBE8CB10262E00A7918D1D6914E9EEC3CA134CF22FA521B051AE9BFD0C70B
ElishGpu0Lower.sys 87936A17308F60146039854E8136C6316362D445B6ECDE8855720D678FD418A1
elishgpu0lab.cat 454F153EE89AE71CA87F7A60CE4FD7377304A9EE8326EC6D5D924A09EB1DAEA7

# 2026-12-13 22:11 UTC+4 — a650-board-pnp, ПК

a650-board-pnp/RESULT.md, before.log:15, pt-run.log:15–28, build-run.log, stack-run.log. .\run.ps1 прошёл. Исправлена повторная инициализация. PnP платы пока только в библиотеке. Ревью S1 — после STOP старая ссылка не должна позволять новый acquire, pin и map. Проверить их отказ и сохранение release, unpin и unmap. Нет подтверждённого владельца APSS и MMU1 в стеке. Без установки, подписи и планшета.

ElishPlatformOwner.lib 3AEC6EA72D2CD964E782D4BE4548646E4024E4DF1F9564741440AD59D99DA335
ElishA650Render.sys E6CAA6539682CA6772608EDF159A969E09ADC61987DE871C6EB90B4F9AF00396
ElishGpu0Lower.sys 88A902F0BFEE8F7F48851131148A31914F54ABCB37A2856A5BBC2B62DBFA4948

# 2026-12-13 22:06 UTC+4 — a650-gpu0-stack, ПК

a650-gpu0-stack/RESULT.md, stack-run.log, tests-run.log и build-run.log. ARM64 и модель прошли, финальный check-stack.ps1 прошёл отдельно. Новый INF объединяет минипорт и фильтр на GPU0 по ../a650-hal-probe/pnp.txt относительно задачи. В 84 SYS из clean-install-20261206/driver-backup литерал grant v5 не найден. Не устанавливать, есть риск потери BasicDisplay. Планшет не затрагивался. Далее подключить владельца питания и MMU1, проверить запрос grant и создание PT через PnP, откат и STOP с сохранением вывода. SHA256

ElishA650Render.sys 43752F72E1281B902431CAAF3AFDA31C032540FF02DDF912864D0B0273295940
elishgpu0lab.cat F2888C82B6A1DA3F69A54C348E222797F86840FBF0E5E66D8827E32773CB3A2D
ElishGpu0Lab.inf 1D7CB23418C8B054F0E53127D03E90D18BDB60AE887151079DAF8A6358674094
ElishGpu0Lower.sys BC37B1D61E3A6A78CABE0940782F7EAB09DA5491FD69DE479E85BD9FD74B5E76

# 2026-12-13 21:59 UTC+4 — a650-pt-guard, ПК

a650-pt-guard/RESULT.md и verify-guard.log. Исправлено раннее отключение конфигурации CX, before-guard.log:10 → mmu1-run.log:10. GX, MMU1 и CX удерживаются при живой таблице. pt-run.log:20–24, 84 отказа питания и ARM64 прошли. ARM64 SHA256 ElishPlatformOwner.lib CFF75EFF2F8E5928FF501F8216A4DD7C28A9A12986349CCB7280F913C152235D, ElishA650Render.sys A5180C9CC0D6F7E12D618E1BEAA0080872C04D29E759506CBAC546EC62CEF612, ElishGpu0Lower.sys 776196EC9A2CD945FD8ADA78D040789ABDABDF6F6C838D514992D056E235D156

Следом определить поставщика grant v5 ниже GPU0 и источник наблюдений единственной привязки, TLB и когерентности. Пустой список может вернуть успех без синхронизации. Только модель на ПК, без устройства, установки и подписи.

# 2026-12-13 21:53 UTC+4 — a650-pt-admission, ПК

a650-pt-admission/RESULT.md и inspect-v1.log. Grant v5 закрепляет владельцев DDR и конфигурации. Подмена блокирует операции с шестью MDL, pt-run.log:18. ARM64, тесты APSS/MMU1 и 84 сценария питания прошли. ARM64 SHA256 ElishPlatformOwner.lib 0303B0589AE4E0296544D65AEDD92F9D2B5C8E94083F878D39669B727E4A766D, ElishA650Render.sys 0E206B0400D028667D88BDC88ECB7B587D50D4148733E7730A804034A69D967E. ElishGpu0Lower.sys 9F387A573C0D36B61D44D5D84D6FAAE74E9E9FF48D4C0BD9F90B99AE28C765E0

Дальше проверить инварианты синхронного завершения 27340 → 1aba8 под удержанием MMU1, активный CB3 и когерентность. Независимый наблюдатель TLB и владелец платы пока не найдены. Без устройства, подписи и установки.

# 2026-12-13 21:48 UTC+4 — a650-pt-completion, ПК

a650-pt-completion/RESULT.md, verify-completion.log и pt-run.log:17. Подтверждены ранние выходы +78/+f0 и обход синхронизации +188 при нулевом счётчике. Добавлены проверки когерентности конкретного MDL и свежести завершения CB3. 25 новых отказов, 84 сценария питания и сборка прошли. ARM64 SHA256 ElishPlatformOwner.lib 6A10A3DC2DE9559FD74231CF0DA74E4D284D96C828B39E1D6DF8063117E97391, ElishA650Render.sys 5510AB9344C110F7FF64F1B8EB0DD128786A8F1C82B8126D7160C694927647A3.

Следом установить доступный источник наблюдения операций CB3 и DMA-когерентности у владельца MMU1. Не выдавать счётчик вызовов за фактическое завершение. Проверить удержание CX/GAHB и APSS/DDR. Пока только модель. Устройство, подпись и установка не затронуты.

# 2026-12-13 21:44 UTC+4 — a650-pt-ranges, ПК

a650-pt-ranges/RESULT.md и verify-ranges.log. Библиотека v1 резервирует три окна и шесть буферов, сверяет фактические адреса. pt-run.log:15–16 прошли 21 прежний и 48 новых сценариев. tests-run.log:560,750 и build-run.log:177 подтверждают 84 отказа питания и сборку. ARM64 SHA256 ElishPlatformOwner.lib 0A1C7D6B089E5A4DD8515CF977BE05FC1A70DA6A54B911CD41AD516B02820791, ElishA650Render.sys DE1149C5AEF06F8494F331D378093BB95779C38B501DA1F41C81927D6E19CC16.

Следом сверить условия освобождения 29a38 и 2ed08, источник подтверждения когерентности и TLB, удержание CX/GAHB и арбитраж DDR/APSS реальным владельцем. Пока лишь модель, без устройства, установки и подписи.

# 2026-12-13 21:32 UTC+4 — a650-pt-life, ПК

a650-pt-life/RESULT.md, verify-life.log, pt-run.log:15. В библиотеке путь v1 create/attach и detach/destroy, резервирование через callbacks под pin. 21 новый сценарий, 84 отказа питания и ARM64 прошли. ARM64 SHA256 ElishPlatformOwner.lib CBC73995E0F7F9BADA531AACF7CF098B2019695B5045BDE6595235D0346225AE, ElishA650Render.sys F9D7173E635B96C132461F1F770ACA8290B71C102CD535138F70E2CDB7AA758A.

Далее сверить флаги дочерних объектов, размещение трёх родительских диапазонов и реализовать reserve/unreserve. Нужны аппаратный владелец, доказательство эксклюзивности, питания и TLB до HFI. Без устройства, подписи и установки.

# 2026-12-13 21:28 UTC+4 — a650-pt-context, ПК

a650-pt-context/RESULT.md, verify-context.log и pt-run.log. В библиотеке выбор CB3 через +30 с проверкой клиента 3, CTXI и указателя после open. 10 отказов до открытия, 20 неверных таблиц, 84 сценария питания и сборка прошли. ARM64 SHA256 ElishPlatformOwner.lib 1A341F682E1825A027AC66413104F020863DF5DE75677DC3B678F7E73E4B3B11, ElishA650Render.sys 35ECAE51DB9C3C814ECB9626D47DD72E8EC98762D51DC37628BAA9EEB94976C8.

Далее проверить семантику detach +a8 (qcsmmu 2c4c0) и release +58 (27ff8), реализовать open/close и резервирование под эксклюзивной арендой. Подтвердить питание, маршрутизацию SID и TLB до HFI. Планшет и подпись не затронуты.

# 2026-12-13 21:24 UTC+4 — a650-pt-origin, ПК

a650-pt-origin/RESULT.md и verify-origin.log. По архивным QCDX и live-dsdt.dsl:68603 для GraphicsGmuPT профиль base 0, bytes 0x80000000, selector 4 при нулевых флагах. pt-run.log проверяет 19 отказов до выделения страниц. tests-run.log:560,750 прошёл. build-run.log ARM64 /analyze, InfVerif, Inf2Cat, ApiValidator PASS. SHA256 ElishPlatformOwner.lib 58D42D409A6192A779286D41DE0016794A4ADF8A5B096E5EA17C80FAE48C8861, ElishA650Render.sys 9539A8C0BA5FD77BC6BFEE8C18F6163D34CBFB46D54CE55DECB5891A28D5BE4D.

Далее проследить заполнение x25+8 и +10 у 266c50, получение и освобождение контекста CB3, реализовать аппаратного владельца open/close. Селектор 4 не уникален. Проверить питание и TLB до HFI. Устройство, подпись и установка не затронуты.

# 2026-12-13 21:18 UTC+4 — a650-gmu-pt, ПК

В a650-gmu-pt/RESULT.md, verify-pt.log и pt-run.log:8–12 проверены привязка шести MDL, неготовая шина, частичная привязка, удержание при потере CX после unbind и возобновление close. Тест использует заменители MMU, аппаратного владельца, транспорта и выделения страниц. В tests-run.log:560,750 прошли 84 отказа питания и общая модель. Независимое ревью ptreview закрыло S1/S2 библиотеки. build-run.log:103–104,160,178 подтверждает ARM64, /analyze, ApiValidator, InfVerif и Inf2Cat. SHA256 ElishPlatformOwner.lib 99EC44082D63773E0BCF94AB95A3ADC8C000029D4EB7BC0712227A7619936A74, ElishGpu0Lower.sys C7411E24AA4081BDA61A4B49AB176B4A9087E457C48070AB0C478062151F75CC, ElishA650Render.sys 1B0F4A9D4E0A9CBABC6D9A397DBB0B2B52513930E993B75E0580A4A7C252CD6A. Подписи, установки и обращения к устройству нет.

Далее установить происхождение двух полей дескриптора при QCDX 266628 и контекста 266c50 для GraphicsGmuPT, проверить владельца таблицы и диапазонов, физическое удержание CX/GAHB и общий арбитраж APSS/DDR. Приёмка требует подтверждения привязки CB3, когерентности и фактической инвалидации до HFI. Указатели по RVA и SID вместо HAL ID не использовать. При потере питания внутри qcsmmu возможен неограниченный опрос.

# 2026-12-13 21:09 UTC+4 — a650-mmu-vote, адаптер MMU1 в библиотеке платформы

См. a650-mmu-vote/RESULT.md. На этой загрузке ELISH_SERIAL прочитан только SCLCK Enabled=1 для MMU1 (clock-live.log SHA256 E9019342FC33A5AEB2BF8BDD608ECC132A648605CFAE0005DB2D85818DC99774). На ПК verify-vote.log и независимая проверка ABI +28. Встроен выбор APSS или сервиса через ElishInitMmu1BoardLocked. В board-test.log:8–11 настоящий код платы с имитацией транспорта проходит удержание CX при отказе отключения MMU1 и последующий повтор. regression.log и build-run.log:100–103,175 PASS. SHA256 ElishPlatformOwner.lib 44539653A6FD74C232B71571A98BA9AEF21DEAC4E923E43BF9D049AF72C96ECE. Нижний SYS 39DA00CE5F0F11F9243E76E79FA70BE4B3CAFFCE564DF539EE61D62229210F1F. Без подписи и установки.

Далее требуется действующий владелец платы с подтверждением идентичности и PnP MMU1, предоставляющий CX/GX, общий арбитраж DDR и операции GraphicsGmuPT для шести диапазонов. Библиотеку пока вызывает только тест. Аппаратное подтверждение требует реальных показаний CX/GAHB под запросом MMU1, sync после отображения, HFI и полного возврата ресурсов. Разрешение на чтение не включает запуск драйвера.

# 2026-12-13 20:55 UTC+4 — a650-mmu-sync, проверка S2CB

Только чтение четырёх MAP в той же Windows на ELISH_SERIAL, закреплённый SSH, время загрузки и модель совпали. a650-mmu-sync/routes-live.log SHA256 B33F84070CD4E07ECCBC75C7E273E09E2CC9DA6BA6CC1E2CE8CB1A6F0125143B. routes-check.log подтверждает CTXI, оба набора INF и константы src/a650_gmu_domain.h:20–21. CB0/1/2/3 имеют SID 0/2/4/5 с масками 401/400/400/400 hex. Модель сравнения всех 65536 SID не нашла пересечений в этих четырёх записях. Для CB3 подходят 5 и 0x405. Это совпадения по маске, фактические транзакции не измерялись. Два ошибочных заголовка отклонены.

Следующий шаг на ПК — связать подтверждение питания MMU1 с работой владельца GraphicsGmuPT и завершением инвалидации. Проверить жизненный цикл шести буферов до HFI. SID 5 нельзя подставлять вместо HAL InputMappingId. Принадлежность потока, состояние аппаратных таблиц, APSS/DDR, CX и DMA пока не подтверждены. Установки и изменений на планшете не было.

# 2026-12-13 20:50 UTC+4 — a650-mmu-sync, ПК и чтение MMU1

a650-mmu-sync/RESULT.md, mmu-live.log, verify.log, tests-run.log 166/560/750 и build-run.log 101/156/174. На ELISH_SERIAL qcsmmu8250.sys по пути запущенной службы совпадает с архивом SHA256 9324E50E1A5980B27134DA1C60DC4D4BD2ADD34FCA1F8F2A5073A862FD8674AD. MMU_ERRATA Type=0 и CTXI CB3 VM4 подтверждены. Интерфейс grant v4 требует подтверждения sync_active и unmap_active с токеном питания. Все 84 сценария модели и сборка ARM64 прошли. Нижний SYS SHA256 576B70C1E4552FB2BC1642CD0C5FF3C3164033BA36BF9E23662FE8379A8D8A7E. Не подписан и не установлен.

Следующий критерий — владелец GraphicsGmuPT с активным запросом MMU1 и проверяемой инвалидацией, удержание MDL до подтверждения, общий владелец APSS/DDR и CX. На железе DMA и HFI ещё не проверены. Чтение не разрешает установку.

# 2026-12-13 20:39 UTC+4 — a650-hal-probe, разовый тест HAL завершён

Windows 11 Pro 26H2 ARM64 26300.10248, bdfsid, ELISH_SERIAL по ADB и Fastboot этой загрузки, текущая Windows подтверждена по ключу SSH, Xiaomi Pad 5 Pro и времени загрузки 20:22:20. BIOS serial Not Specified. Допуск на один запуск использован. В a650-hal-probe/preflight.log и dry2.log проверки до запуска, независимое ревью halreview после исправления порядка очистки без открытых S1/S2. live.log подтверждает SHA256 SYS 6777FC56B720EA7542B3C8C5A7A3200A2C61EE665739DBA459721D6A684B70C3, START/STOP/DELETE/TRACE_STOP=0, после сверки двух копий REMAINS=0,0,0 и BasicDisplay Running. Без изменения BCD, KD, настроек MMU, питания или перезагрузки.

probe.etl SHA256 0305514B1C4A46329BD78F5A08BC603F8DDEC86EA3A3C05AF81A9D1E21A4043B. stats-live.txt показывает 0 потерь. Get-WinEvent (events.xml) вернул 15003 с сырым EventPayload. tracerpt восстановил имена обоих событий в trace-live.xml 95–126. Сверены payload, Summary/Complete и отрицательный тест усечения в verify-live.log. В decoded.log Gpu0, Mmu1, PepIcb и HalV2 успешны, QueryInputMappings(GPU0) дал 0xC0000002 STATUS_NOT_IMPLEMENTED (WDK 26100 shared/ntstatus.h:2084). Число входов неизвестно. Наличие интерфейсов не подтверждает доступ к питанию.

Следующий шаг на ПК — сопоставить путь MMU1 qcsmmu с доступными документированными средствами получения домена для GMU на этой платформе. Критерий — подтверждённая привязка выделенного потока и законный владелец до отображения памяти. В a650-hal-domain/src/elish_gmu_wdk_map.c:172–174,203–215 этот статус блокирует CreateDevice. Не подставлять SID из модели. Причина отказа и роль IORT не доказаны. Новый запуск на устройстве не согласован.

# 2026-12-13 20:32 UTC+4 — a650-hal-probe, SSH чтение завершено

## 20:32 UTC+4. Проверка Windows с закреплённым ключом текущей установки

Xiaomi Pad 5 Pro, Windows 11 Pro 26H2 ARM64 26300.10248. desktop.log SHA256 A3898EC5518039B7A06D7C369EBFBAB9D93CCB3C236DA926EF7979738C49C6CB. Оба устройства PnP имеют код 0. GPU0 REV_0D1E обслуживает BasicDisplay (Running), MMU1 REV_0002 обслуживает qcsmmu. В pnp.txt SHA256 5760BB7856014904EC14D399C093F83B43FC50758692E8D83AF4B2B2FBA3A561 включены оба точных интерфейса из probe.c. check-pnp.py обратимо восстанавливает русские строки PnP из interfaces-utf8.log. HAL, домены DMA и питание этим не проверены. Следующий критерий — получить полный ETW с результатом QueryInputMappings после отдельного допуска и ревью.

# 2026-12-13 20:26 UTC+4 — a650-hal-probe, временная Windows

Проверка на ПК и подписание диагностики завершены. См. a650-hal-probe/RESULT.md, run2.log, auth.log, validation.log. SHA256 ElishHalProbe-20261213.sys 6777FC56B720EA7542B3C8C5A7A3200A2C61EE665739DBA459721D6A684B70C3. На устройство не ставили.

Разовый допуск использован. ELISH_SERIAL Android _a → Fastboot → bdfsid SHA256 B635AACA79B5C25D79BF10758851A70A8EB2DB7F74BC019FD1E0731E71D3FEC2. boot.log содержит OKAY, пользователь подтвердил Windows. Прошивку, слот, BCD и KD не трогали. В windows.log отказ проверки старого профиля SSH. Для чтения PnP нужен профиль текущей установки, успех только при совпадении ключа и получении модели, версии, GPU0, MMU1 и BasicDisplay.

# 2026-12-13 20:10 UTC+4 — a650-hal-domain, ПК
work/tasks/a650-hal-domain/RESULT.md, tests-run.log 110–111, 625, 633, 749, build-run.log 99–101, 157, 175, render-only-arm64/out/ElishGpu0Lower.map 142. Третий прогон прошёл. Добавлен путь собственного домена HAL v2 для подтверждённого входа GPU0, grant v3 и runtime v10. Шесть отображений, HFI, OOB, повтор detach только в модели. Без устройства, подписи и установки.
SHA256 LIB CC3EF2AA1E56A2FB058C9DEE7EB29392C5EBA05A9E9F95C54780C8B4060C85A5 LOWER 1EE053F2F836682C3907A9F549F8DD8C6B9A6792897534C24F8CD1E1296BD029 RENDER 655B54C7C1F99E68EF2423CCFC62D8996C138B070D129EF434E187C7C6C016F2
Далее подтвердить реальный вход Windows и выделение GMU на MMU1 (src/elish_gmu_wdk_map.c 159–235), источник grant v3 и общий APSS/DDR и CX. Если HAL не видит привязку, нужен реальный поставщик страниц MMU1. Критерий — шесть отображений до CM3, HFI и fence на устройстве, возврат ресурсов. VidMm и D3D открыты.

# 2026-12-13 19:41 UTC+4 — a650-gmu-oob, ПК
work/tasks/a650-gmu-oob/RESULT.md, tests-run.log 605–606, 623, 627, 631, 746 и build-run.log 99–101, 157, 175. Второй прогон прошёл. По Linux v6.6 и Xiaomi elish-r-oss реализован GPU_SET после HFI, снятие после SQE, поздний ACK после reset CM3, повторный запуск модели. Grant v2 и runtime v10. Подписи, установки и доступа к устройству не было.
SHA256 LIB FAE7E4B4579318815FA9D5CD217C79A2B87C2062D6972F8DA145955D7D0CA9BA LOWER 993EE78B6CE8BD83D2C8012511F6BDFD3F98096C617D45997D97DB3637D9D761 RENDER 1C2B23C02F8BED3BFF0FA239EBC01618BEAE1C924FEC4D0C5AD6EAB238A8CDDD
Далее требуются владелец APSS/DDR и CX, домен MMU1 и подтверждение эксклюзивности non-legacy OOB (src/elish_platform_owner.h 28–31). При первом запуске подтвердить HFI, свежий ACK GX и fence. Удержание до остановки экспериментальное, штатный runtime PM и D3D остаются открыты.

# 2026-12-13 19:31 UTC+4 — a650-shared-power, ПК
work/tasks/a650-shared-power/RESULT.md, tests-run.log 591, 617, 621, 735, build-run.log 99–101, 157, 175, mmu1-run.log, apss-run.log и lifetime.log. Третий прогон прошёл. Единое резервирование слота APSS, внешний сервис SN11/CN0 и DDR, запрет DMA при потере подтверждения. Шесть ACK HFI только в модели. Без планшета, установки и подписи.
SHA256 LIB 8DB099C41B53AAE62562E48030CBDC845AD4ADBE2EB2D10D39C0E2F4ECC0682D LOWER 408E017F214788455F1FA63E8547641DB11518A234D02D8B2731B610A4E40C6C RENDER 7C64FEBFE0CEC37A32A3299CD4C207A45531AA095954C3EFEEBD1C132A7F1EBB
Далее нужен реальный владелец, вызывающий src/elish_board_source.c 199–228, с общим APSS, MMU1 и GX. Сохранённый PEP0 этого не выдаёт по work/tasks/gpu0-trial-20261213/end-to-end/windows-pep-icb/RESULT.md 5. Критерий — аппаратные квитанции до DMA, HFI и fence, затем возврат ресурсов. VidMm и D3D открыты.

# 2026-12-13 19:13 UTC+4 — a650-board-owner, проверка на ПК без выпуска
work/tasks/a650-board-owner/RESULT.md, tests-run.log 583–603 и 717, build-run.log 99–101, 157 и 175, apss-run.log, mmu1-run.log, lifetime.log. Третий прогон прошёл. Обработчик ElishGrantGuid и SN11/CN0 в ARM64 LIB. Исправлены удержание до trigger и потеря последнего ключа при отказе pin. Только модель вызывает обработчик. Без планшета, подписи и установки.
SHA256 LIB E2D890AEC565380CFDCE9BC9ADFD23D4BA1D39D09F2D7E12570964DFD1F3F175 LOWER B5BE839DD9A1C132E9AE68EFA56A879F3755ADAB717B4CEC89EE66C7DF621D3A RENDER 398432016386A47217B427E9A17FB110EFA687EDFE8BE099E3FE7B97F3AD1902
Далее требуется вызывающий драйвер с общим арбитром APSS, доменом MMU1 и питанием GX. Проверить выдачу интерфейса и подтверждения до HFI, освобождение с сохранением запросов соседей. См. work/tasks/gpu0-trial-20261213/kd-icb/RESULT.md и end-to-end/host-rpmh/RESULT.md. VidMm и D3D остаются открыты.

# 2026-12-13 18:56 UTC+4 — a650-bringup, рабочая ветка без выпуска
work/tasks/a650-bringup/RESULT.md, mmu1-run.log, lifetime.log, tests-run.log 117–118, 132–133, 583, 596, 600, 681, 713, build-run.log 98–99, 155, 173. ARM64 и модель прошли. Добавлены запрос MMU1 v1 после grant, DRIVERCAPS для runtime power, GRAPHICS на узле 0, защита записи в кольцо и очистка по последней ссылке. Ревью STOPPED пройдено. Без устройства, подписи и установки.
SHA256 LOWER 6191C9C256CD12F957369D84CF57731A43A06DD9EE1D759650100B7F591FAA1D RENDER 3673C3D677592FC23495488C4339D3181D4E6D9A5548C84F18F20206C041169B
Далее нужен реальный поставщик ElishGrantGuid для MMU1 и общего владельца APSS/DDR с GX. Успех требует подтверждения владения до первого HFI и освобождения при отказе. Отдельно согласовать VidMm и виртуальную отправку команд. При постоянной занятости DDR после восьми повторов остаётся удержание объектов.

# 2026-12-13 18:34 UTC+4 — 0.7.48, отдельный нижний ARM64 SYS и runtime v9
work/tasks/a650-v0748/RESULT.md, verified.log 147, 588–594, 675, 707, 805–806, 861, 879, lifetime.log, cycle1.log и cycle2.log. Два SYS прошли ApiValidator. Фильтр в render-only-arm64/out/ElishGpu0Lower.sys, в ROOT INF он не включён. C6014 исключён только в AddFilter, модель срока жизни объектов прошла. ПК без подписи и устройства.
SHA256 ZIP 89041CDE5F632294E630AC4ADD2CAE614AA6AE11CFC239F5512AD7F52CFCE8C1 LOWER 8706BA4B9A8FE1C906938EC8EB742332F44D723B91BDC5165A72B32BE1D575E2 RENDER FBCE48085DF69A8B6930D3C5F9B86164EB98ECB9D3512607A1FB1526668DD2E4 LIB 6057B4C04A299C2282AEA5AC9C775488F569295483F8A83E40AA40B46D97A412
Далее защитить интервал записи DMA ring от surprise и завершать drain по последней ссылке после восьми повторов. Проверить удаление между RPTR и записью и поздний возврат lease. ElishGrantGuid v1 пока без аппаратного поставщика MMU1, APSS/DDR и GX. Без него v9 не публикуется. Не устанавливать.

# 2026-12-13 18:19 UTC+4 — 0.7.47, реальные смещения FWT4B и выделение IOVA в интерфейсе v8
work/tasks/a650-v0747/RESULT.md содержит весь путь до D3D. verified.log 65, 108–112, 587–592, 673, 705, 801, 867 и hfi-layout.log. По work/runs/fwt4b-post-20261118-hfi-q118.bin и qdata.bin проверены 30 полей и 6 пар команд и ответов. HAL и отдельный поставщик выдают адреса журнала и HFI в модели. Сборка ARM64, ревью и повтор модели прошли. Без устройства, подписи и установки.
SHA256 ZIP 72D15525546D80C75D2D8C6BF7C134D23EEFF5559107EBDDE6F6DC5531666C9E SYS 81B025936F756D3F2718F497EE43A20D3DF8CF0663B5ED493BE9135F7FD32676 LIB B84FA16C85537B4B37AC7728ADD0829549750311C0A950786BE963991F3013E1
Далее нужен реальный нижний драйвер с ресурсами ACPI GPU0, эксклюзивным доменом MMU1 и общим арбитражем APSS/DDR. Критерий — публикация v8 и полный возврат ресурсов при отказе. ROOT не устанавливать для аппаратной проверки. Отдельно остаются GX, PIL/ZAP, SQE, IRQ, WDDM allocations и UMD.

# 2026-12-13 18:07 UTC+4 — 0.7.46, три участка ICACHE и интерфейс v7
work/tasks/a650-v0746/RESULT.md, verified.log:85–86,584,588,669,701,797,862 и ../a650-provider-study/icache.log:20,34–42. Образ p2j 0x71 и linux-firmware побайтно совпали. ICACHE 144 КиБ по трём резервам, шесть отображений GMU. ARM64 и модель прошли. Только ПК, ROOT, без подписи и деплоя.
SHA256 ZIP A292384EF5F0270DD4459C2F184A962B4EACCDE3C9BB7BEE0E2F5E6A3DFEF3BE SYS 8C276343A754D9012FBFA194F31A34CDDC768C5EA47B287BAB15B600C029E7DB LIB 89DDA61B5E093BFA2831E3A510EAD2A5526EB175ADD3DC0142BBF120DCE626F2
Далее реализовать поставщика MMU1 с выдачей реальных VA HFI и log до публикации профиля, синхронизацией и удержанием до drain. Подтвердить общий арбитраж APSS DDR. Реальную работу ускорителя не проверяли.

# 2026-12-13 17:57 UTC+4 — 0.7.45, четыре страницы журнала GMU и ветвление HFI
Дополнение ревью. Профиль очередей HFI оставлен для linux-firmware (build-offline.ps1:78–82, src/a650_hfi.c:39–49). Его версия 0 и размер в байтах соответствуют https://github.com/torvalds/linux/blob/master/drivers/gpu/drm/msm/adreno/a6xx_hfi.c#L1092-L1128 . Архивный p2j 2be63c–2be680 использует 0x20 и размер в DWORD. Путь выделения памяти исследован отдельно от протокола очередей, совместимость разных профилей не предполагается.
work/tasks/a650-v0745/RESULT.md, verified.log:86,583,668,700,796,861 и ../a650-provider-study/flow.log. ARM64 и модель прошли. Размер и кодирование журнала по p2j сверены независимо. В модели база 60005000 даёт 60005003. Только ПК, ROOT, без установки.
SHA256 ZIP 7A8445ADC0D97CAFFD28DB187F5D9E5CC8EE184A532BC4AD70B63B67AF9B68F9 SYS D9F2AA5EC6A05857DD3870BBCA839C3AD39C8C8085B008ADB6A2C34C5E7C334D LIB 0B97332DA2A1F757EACBEA65294E32DAF7AEC6F7BB3763201F6A787C0EE85415
При H+228=26a170 и vtable 14bfe8 HFI использует динамический VA через +70 и MDL через +98. Прямая ветка 8c18 при W1=1 пропускает ожидание. Далее определить выбор ICACHE через GmuCached и подтверждение sync с учётом +269c/+2210. Требуются аппаратный поставщик MMU1 и общий владелец DDR.

# 2026-12-13 17:48 UTC+4 — GraphicsGmuPT и питание, исследование на ПК
work/tasks/a650-provider-study/RESULT.md, verified.log, pages.log и layout.log. На закреплённых p2j и qcsmmu проверены 14 вызовов. В v1 +90 и +120 структура согласуется с MDL по ARM64 WDK. +e8 резервирует VA. KeFlushIoBuffers не подтверждает TLB. Снимок kd-icb совпал по 37 BCM, без SN14 и SN15. Пакет 0.7.44 и планшет не менялись.
SHA256 RESULT 58A4A95C0B25D27EBA888587B069420387B851D91ECB67E39948C4D34ECB336A verified.log 01BB2FB216E782F3AD62CF3BCECCED934E97E15B947021F3EE29A8551769BE8E pages.log B511DF4D5CE22D0553DFD7D4A705CCE51177984777F0FF44DDCCF2A0F86826B4
Далее установить выбор ветки 88 или 98 от HFI/ICACHE и завершение инвалидации после f3a8/ef18. Требуется общий владелец APSS с подтверждением DDR без нарушения чужих заявок.

# 2026-12-13 16:25 UTC+4 — 0.7.44, повторный запрос профиля при StartDevice
work/tasks/a650-v0744/RESULT.md, verified.log:577,582,667,699,795,860, probe/verified.log:59–60, probe/preflight.log. ARM64 и модель прошли, диагностический SYS отдельно, 14 сценариев и 8 тестов предварительной проверки. На этом шаге только ПК.
SHA256 ZIP D07DD8EEC40D0CFDFFBBFB6FFE093F42C98BD03D45A9B42FF3D1E81E2EB59255 SYS 1ED413DD3FE8ABC743785479F022A4F36BEC4AE53E3EFF4804BC012DB6A1C009 LIB 73C22A2077069697603C37A1CDF9A76434ACC3D15BCDB44D62EB60246763D2B2 ElishMmu1.sys 665FA46DC3C018619DBE5439424C0B9A19A28F386689B162FEEDFF12CE799796
ROOT остаётся без аппаратного поставщика. Далее подтвердить реальный GraphicsGmuPT и арбитраж DDR. Перед проверкой v1 решить вопрос с неограниченным ожиданием PnP. Первый отдельный тест с допуском — только предварительная сверка EL, BasicDisplay, MMU1 и хеша qcsmmu. Не ставить SYS.

# 2026-12-13 16:13 UTC+4 — 0.7.43, сквозное подключение DDR и MMU1 до WDDM IRQ
work/tasks/a650-v0743/RESULT.md, mmu1.log, verified.log:547,572,581–584,641,666,698,794,859. ElishConnectPlatformLocked в src/elish_platform_owner.c:183. Изменён размер ElishPlatformOwner. ARM64 и модель прошли. IB → WPTR +9 → имитация fence → IRQ/DPC → Windows 43 → unmap.
SHA256 ZIP 2D7BC5C6B5CB75F07C4F16D5F3F80E989972398DED6D3BEEDC946C0CCA7C4648 SYS 768D95D754A9CE2E97868FC63BC04230675EE9A7709AD14611B97D64F38D50F8 LIB 881A07A53F54B4E44911B7EBC74050C85881D77949FD9172DD718612DD24F5C9
Архив E190 без IORT, qcsmmu v1 не является HAL-доменом. Далее установить контракт GraphicsGmuPT от создания до освобождения в нижнем драйвере. Общий DDR, GX, PIL/ZAP и IRQ на устройстве не проверены. Только ПК.

# 2026-12-13 16:09 UTC+4 — 0.7.42, общий DDR и HAL GMU
work/tasks/a650-v0742/RESULT.md, verified42.log, verified.log:547,572,639,696,792,857. ARM64 и модель WDDM прошли. ElishInitHalServicePlatform в src/elish_platform_owner.c:176 принимает выделенный HAL-домен и сервис DDR. Повтор после FlushDomain без двойного снятия отображений.
SHA256 ZIP AB0DFD86575FF646353CD8E5930C8E8662FFC581E793D06B8521C06780DFFEAA SYS ABFB6501EA06F323913B1729DE9C7F508D00694B1D6A07124A5B3AF47C3BCC0B LIB FEAE16AD854CB4D5504A6425E28F6CA69E720B277DD31AB1B1B179FD20F1A8F7
По архиву проверить, какой нижний драйвер MMU1 может предоставить выделенный домен HAL или операции GraphicsGmuPT. Критерий — доказанный интерфейс и срок владения. Реальные DDR, MMU1 и IRQ не подключены. Только ПК.

# 2026-12-13 16:05 UTC+4 — 0.7.41, поздняя готовность ACV
work/tasks/a650-v0741/RESULT.md, baseline.log:9, apss-check/verified.log:13, verified41.log, verified.log:547,631–632,688,784,849. ARM64 и модель прошли. 14 частичных ответов, WDDM при ACV на 200-й проверке до DMA, один запуск RPMh.
SHA256 ZIP 31441EE673D1F88B75F8EE5A61A286DCE9A4D6DA99C6BD4A52070E3294D353B6 SYS EF25F09207BF9ACDEF71DBE51931371A9FFBBF1A800E3F6863B307A45FC522B8 LIB 2AAA50216F0B121AB71BE083BDBACECE63F241ECA492D3B4142606DB4A47C4EA
qcpep +8 выставляется на 0x11415c для типа 2. На 0x113934 конструктор даёт 0/1. Проверить изменения типа до отправки DDR и источник типа 2. Реальные DDR, GraphicsGmuPT и IRQ не подключены. Только ПК.

# 2026-12-13 16:01 UTC+4 — 0.7.40, повтор завершения DDR через уведомление
work/tasks/a650-v0740/RESULT.md, baseline.log:9, apss-check/verified.log:14, verified40.log, verified.log:547,687,783,848. ARM64 и модель прошли. На двух слотах по пять последовательных ошибок чтения устранены повтором без повторной отправки.
SHA256 ZIP 5BF4696A1BAE19390612B2B8E7BDE4D0B9C6D66384FDDA5C22EF6D7E92608B65 SYS FBB8A8A6B7067AE8D625614B16C14094C7D56A40BAF94EADBC6338C42D72BE88 LIB 6836342D100EA1A5BFDB0799A292729B73010F5CFE381CA6B97BE826F02FC5A0
qcpep W22 хранит последний ненулевой результат 0x1333b0. Тип 1 ждёт продвижения головы списка. Далее проверить, когда +8 на 0x10d808 исключает удаление и сигнал. Реальный владелец DDR, GraphicsGmuPT и IRQ не подключены. Только ПК.

# 2026-12-13 15:56 UTC+4 — 0.7.39, маршрут GFX3D и статусы APSS
work/tasks/a650-v0739/RESULT.md, verified39.log, apss-check/verified.log:13, verified.log:547,687,783,848. ARM64, 84 отказа питания и 180 смешанных статусов прошли в модели. Маска статуса на устройстве не подтверждена.
SHA256 ZIP 8EE3DFA12A3A864F55BBA936E74B888B964B567B2583A4CD62C16FC13277A5C2 SYS 25DE0F9F558ABCBB480846926EF396A93D4D08808F83F997414EEA1BB80B1220 LIB C24219A9EDB5614016D7E25238408290E5A0192FAFE0B17C162C02C95207DD87
qcpep 6:0 → 0x1b0160 только общий арбитр, SH0 и MC0/ACV. +8 возвращает +0x30, плагин 0x12e580 → 0x1308a8 → 0x133250. Проверить W22 на 0x133664 и условие ожидания для GFX3D. Реальный владелец DDR, GraphicsGmuPT и IRQ не подключены. Только ПК.

# 2026-12-13 15:50 UTC+4 — 0.7.38, питание до выделения DMA
work/tasks/a650-v0738/RESULT.md, verified.log:547,552,563,687,783,848 и verified38.log. ARM64 и модель прошли. 84 отказа, шесть до первого CreatePhysical. src/a650_windows_io.c:860.
SHA256 ZIP 14CD241D151DE7C4B06E97BF22DB7B6C4C5DE410480D95E53B4963128244334E SYS E1C2C8EEA472C6F17D2FA4F9A3D2553BE8CE2503ABEA64B622D24B80D4709CE4 LIB 382241162639EFC3484B3FA4D42709C2B4FB04B7EC78669144597F89059651A0
qcpep 0x107ba8 → +0x30, условный 0x107940 → +0x34. Далее проследить 0x1a0840 → 0x1ac0a0, заполнение +8 и выбор арбитра GFX3D. Критерий — завершение DDR для конкретного клиента. Реальные DDR, GraphicsGmuPT и IRQ не подключены. Только ПК.

# 2026-12-13 15:43 UTC+4 — 0.7.37, потеря IRQ перед WPTR
work/tasks/a650-v0737/RESULT.md, verified.log:115,523,528,539,617,663,759,824 и verified37.log. ARM64 и модель прошли. 4 отказа до WPTR и сохранение pending после dropped при потере маски. Чтение маски на устройстве не подтверждено.
SHA256 ZIP 4BF89AB3805F339EED69C1A27C4379E992791864301F66E22E0E5B1962789D7D SYS A0228AB001D5D835D2B0771A7C520BF05E45D6777E292E298CBB8B7204ACDECD LIB 1A64FC5953B75EB23AC2A2F4B3FFF001DDCE4E6C0CC5B6558DEBD13C34BF6A91
qcpep 0x153444 создаёт пустой список. Далее проверить указатели в данных на 0x1d48f0 и связь GFX3D с обработчиком. Критерий — прослеживаемое завершение DDR для конкретного клиента. DDR, GraphicsGmuPT и аппаратный IRQ не подключены. Только ПК.

# 2026-12-13 15:38 UTC+4 — 0.7.36, маска IRQ и контекст потока
work/tasks/a650-v0736/RESULT.md, verified.log:522,527,538,616,662,758,823 и verified36.log. ARM64 и модель прошли. При потере отключения IRQ память удерживается до подтверждения нулевой маски. Чтение регистра на железе не проверено.
SHA256 ZIP 161B404A36916F119145382920BE22FFF5D2F319F04C10CE2A38795168226F09 SYS 1780DE1340205B009025E082A43A0B6F79C6C6C374E8C53F3331EE62D040B1E3 LIB CD6959BABD8DC47845CE397F10650E31EDDB224FDBAC8433BB1E418F6476491D
qcpep 0x1530e0 ищет младшие 32 бита указателя потока. Далее проследить заполнение записи +8 и извлечение из +0x58 до очистки +0x80 для GFX3D. Проверить чтение маски в архивных трассах. Реальные IRQ, DDR и GraphicsGmuPT не подключены. Только ПК.

# 2026-12-13 15:25 UTC+4 — 0.7.35, повтор F0 и защита HFI
work/tasks/a650-v0735/RESULT.md, verified.log:522,527,538,660,756,822, verified35.log. ARM64 и модель прошли. 78 отказов, удержание четырёх отображений при потере CX и Stop после восстановления. Старый номер DDR при том же пике отклонён до DMA в модели F0 → F1 → F0.
SHA256 ZIP 00915A64FED3B439756FBA3651248CEE408CDD104291DB8571C6622584D967A3 SYS 181C9515B849F38133EAF28F750DB693E323F43CB76F8EBE01730713B1BD760D LIB 907ADDEA221D91511EB84567F76C4979340FB102F127FD87F25C2FB68C7C679A
Обычный путь 0x107ba8 → 0x107c84 → 0x1079e0 очищает +0x80. При бите 2 в +0x98 через 0x108278 клиент помещается в список +0x58. Далее найти обработчик списка и подтвердить маршрут GFX3D. Реальные IRQ, владелец DDR и GraphicsGmuPT не подключены. Только ПК.

# 2026-12-13 15:17 UTC+4 — 0.7.34, подтверждение DDR до снятия reset CM3
work/tasks/a650-v0734/RESULT.md, verified.log:123,330,426,452,548,614, verified34.log. ARM64 и модель прошли, 30 отказов. Внутренний интерфейс v6 требует совместной пересборки владельца и минипорта.
SHA256 ZIP F14BDF7FCF284236B18C003E0AC471A58F0EB9371965A108A2951803100D1E64 SYS 10F917E59D58D83678C01E0EB6969A40DEA743D6B01A4DCA2E3863D57F294960 LIB 63499A41821C650B7BCC8A6EFDE595D043D7CDFBA90E7184F8EDC490ADBDA8A3
GFX3D BUSARB без NAS, +0x48 → W6 → +0x54 даёт 0 для OR. Проверить очистку +0x80 на 0x1079e0 до следующего F0 после F1. Реальные IRQ, владелец DDR, GraphicsGmuPT остаются открытыми. Только ПК.

# 2026-12-13 15:10 UTC+4 — 0.7.33, питание до и после привязки DMA
work/tasks/a650-v0733/RESULT.md, verified.log:258,380,476,541, apss-check/verified.log:9–14,20, verified33.log. ARM64 и модель прошли. 12 отказов DDR и CX/GAHB/CX. Последний номер зарезервирован для снятия GPU.
SHA256 ZIP 38DD8DC9B61787B17D06864985D9A8AF5CF6C2D26DD7DE7F03D0C2B0DB89F948 SYS C69BFBF4AF06DE0718A4FE0278ED2DC7A2BD6C4FB06DC1095F32F39B42202BD7 LIB 9573161350F787B5B609D309DEC3C10A37E446DC33A2834C22F058E03E2AE640
VCD 0/1/11 из AUX[6] соответствует +0x18. Далее установить значение BUSARB +0x54 у активного GFX3D перед 0x991f4, включая копирование структуры. Реальные IRQ, владелец DDR и GraphicsGmuPT не подключены. Только ПК.

# 2026-12-13 15:04 UTC+4 — 0.7.32, удержание уведомлений APSS
work/tasks/a650-v0732/RESULT.md, verified.log, apss-check/verified.log, verified32.log. ARM64 и модель прошли. Два удерживаемых уведомления блокируют закрытие до возврата обоих. Пересобрать потребителей ElishApssWdk.
SHA256 ZIP 1D4B6D2C741670774496E843DDE17499FD149A35CFAC2BD9F108F56D60668149 SYS 9694104A0C81D450A31D2977E8D2E73CF583DBA2841DB0A0D877759D66435521 LIB B7293CF9534C44F582750FD9F4C4F7AA56AD093301F59F56C82555E6CB9196C0
Далее привязать флаг [x19+0x80] в 0x12e854 к клиенту GPU и проверить поле +0x18 в 0x133378 при группировке. На этом пути flags=0 даёт 0x10108, flags=1 даёт 0x10008 на конце группы. IRQ, очередь, владелец DDR и GraphicsGmuPT требуют реальной интеграции. Только ПК.

# 2026-12-13 14:58 UTC+4 — 0.7.31, частичные подтверждения DDR
work/tasks/a650-v0731/RESULT.md, verified.log, apss-check/verified.log, verified31.log. ARM64 и модель прошли, 7 масок на каждом слоте. Пересобрать потребителей ElishRpmhTx. В qcpep 0x1120ac тип 2 даёт 0x10008, для 0x10108 требуется нечётный тип.
SHA256 ZIP 80D274686073C609F632B82ED94A9F6C080BB0659ECACB238F8A061B745D3050 SYS FDB9BE2156F9B8BD88F3CF61E2D630E3A6C090831B993434B74634ACD1D1A8C7 LIB B918717E1B4BF968CE339390579999D7F7C64C85407D6355763B2010752B8697
Далее проследить тип до 0x1120e0 отдельно для MC0/SH0/ACV. Потребитель +4 не установлен. Реальный владелец DDR, источник IRQ и GraphicsGmuPT остаются открытыми. Только ПК.

# 2026-12-13 14:54 UTC+4 — 0.7.30, проверка уведомлений DDR
work/tasks/a650-v0730/RESULT.md, verified.log, apss-check/verified.log. ARM64 и модель прошли. Позднее сообщение GPU не забрало IRQ USB. В ../a650-pep-ddr30 относительно каталога версии см. verify.py и verified.log. Для типа 2 qcpep сохраняет ответ и пропускает обычное пробуждение.
SHA256 ZIP A2D9D090E208BE01D7E2C8F1AEB0F9103488A1D5E498D8FFF6DEAA991A75425C SYS CF6A05A3117CFADA36BC2C0B43B141367A45F6A59F785FC6D7A12DA34F33AE3E LIB F40558E9AC2D64A15A4766CA2E46F8BD3CD5D3B865B74D2F2F68714F6A1E62C4
Далее найти потребителя +4 и проверить типы MC0/SH0/ACV до выбора механизма подтверждения. Нужны реальный владелец DDR, источник IRQ и GraphicsGmuPT. Только ПК, без планшета, подписи и деплоя.

# 2026-12-13 14:49 UTC+4 — 0.7.29, проверка DRV2 и номера транзакции
work/tasks/a650-v0729/RESULT.md, apss-check/baseline.log:8, apss-check/verified.log:8–9, verified.log:243–244,451,516. ARM64 и модель PASS, 32 неверные выдачи отклонены. src/elish_apss_wdk.c:10–20. Изменена структура ElishApssGrant, нижний поставщик требует пересборки.
SHA256 ZIP 1BAF6901365B95849E5B5C905408895E9C4BDA8DEAC4421AD14785DDF5491C78 SYS 685141F324F15968FE0ACDB7CE6B9F7D4595A2B8243FC938D73CF68F53E6E566 LIB DA6976FDCCF85DABADB249995990DC175462E72E9F4FD22DCD9FC064B84C9686
В a650-pep-ddr29/verified.log, status.log, barrier.log и wake.log зафиксированы запись ошибки преобразования 2 на 0x12e648 и отдельный путь ожидания. Далее на ПК проверить совпадение номера при обработке IRQ 0x10d458 и выдаче события. Реальный доступ к DDR и GraphicsGmuPT не подтверждён. Планшет оставить в Android, без установки и подписи.

# 2026-12-13 14:43 UTC+4 — 0.7.28, повтор проверки завершения APSS
work/tasks/a650-v0728/RESULT.md, apss-check/baseline.log:8, apss-check/verified.log:8–9, integration.log:243–244, verified.log:515. ARM64 и модель PASS. src/rpmh_boot.c:69–113. После 10 ошибок чтения и в StopDevice нет повторной отправки либо очистки IRQ.
SHA256 ZIP 739F2B930D575CC70D48BE52A7D73A5BA2E5803FFE69A691736372C8AF888C26 SYS 102C40CBB246C54C0D1E0EC7A3C2E150C3963E9E4E558BEA4D5CEC4D97B4F6B1 LIB ED2412F7D568C517F918189E1B785B8CBB06C0648CEBE66546DF098F510318A0
В a650-pep-ddr28/verified.log проверено ecbe47a8 → NPUR → AGR0._PUR процессоров. BUSARB 0x99374 не проверяет возвращённый W0. status.log и init.log показывают только чтение и обнуления 0x1d4e70 при поиске прямых ссылок. Далее на ПК проверить косвенные обновления через 0x103470 и путь завершения RPMh, нужен ACK конкретного запроса. GraphicsGmuPT не привязан. Без подписи, установки и доступа к планшету.

# 2026-12-13 14:34 UTC+4 — 0.7.27, подтверждение DDR и CX/AHB после DMA
work/tasks/a650-v0727/RESULT.md, verified.log (round1, строки 234, 243, 354, 450, 515). ARM64 PASS, шесть отказов до GMU с освобождением ресурсов. src/a650_windows_io.c:832, src/ddr_owner.c:198. Сверка a650-pep-ddr27/verified.log, parse2.log и clean-install-20261206/gpu-ssh/live-SSD3.dsl:301–330 подтверждает BUSARB F0 (1,0), F1 (0,0), без доказательства ACK.
SHA256 ZIP B74AF2D4F8C87F80665B99DA23453126FD5BDA3B1A8FFEA3B3E4D4EE3409C700 SYS 296D7A9DD8F774945E9EF39039C43F1F493DAFB06E216480B83EE473A6F3B368 LIB 239D02AF2E45A43D7F7755210E2DC3412FE8CE72C0C5C4C5ED669BCC0948E6D6
Далее на ПК установить назначение индекса ecbe47a8. По a650-pep-ddr27/action.log:783–836 код qcpep выбирает максимум, ограничивает индекс, передаёт 12 байт в вызов 0x44d8. Проверить получателя и семантику результата, отдельно путь завершения BUSARB. Интерфейс подтверждения DDR и адаптер GraphicsGmuPT не установлены. Без подписи и установки, планшет оставить в Android.

# 2026-12-13 14:25 UTC+4 — 0.7.26, отдельный клиент GPU у общего владельца DDR
work/tasks/a650-v0726/RESULT.md, verified.log (round3, строки 210, 218, 329, 425, 491). ARM64 и модель PASS. PnP v5. В WDDM 4 запроса GPU и 1 USB, после снятия GPU сохранены MC0/SH0/ACV. src/elish_platform_owner.c:170 и src/ddr_owner.c:229. Устройство и подпись не затрагивались.
SHA256 ZIP 93B17B62DA5E296690E3C0F9AFCBBA92747DCAF2EDDC6E264E02B0CAED356B19 SYS 5004EA1FE0F59E7624FC2E66241D313D14E5C01D6A166CEC5D9AE77B3750B5EF LIB F25C31C34EC70D1F670137B3703F4C04092470883663847010F80CF5B12A5915
На ПК проверить по локальным данным наличие у платформы отдельного интерфейса запросов DDR помимо ICB v1. Нужны источник подтверждений и возврат запроса GPU без затрагивания соседей. work/dev/d3d-dispfloor/ref-live.dts:5868, gpu0-trial-20261213/end-to-end/windows-pep-icb/RESULT.md:5 и gmu-owner/RESULT.md:3. Реальные APSS и GraphicsGmuPT ещё не подключены. Планшет оставить в Android.

# 2026-12-13 14:19 UTC+4 — 0.7.25, второй путь отображения памяти GMU
work/tasks/a650-v0725/RESULT.md, verified.log (round2, строки 197–199, 405, 470). ARM64 PASS. ElishInitMappedPlatform в src/elish_platform_owner.c:156 принимает операции владельца MMU1. В модели 12 возвратов, отказ до APSS и повтор после тайм-аута. Реального адаптера qcsmmu ещё нет.
SHA256 ZIP 6BD52747624594050C6F56ADE31B42E68739F37D76C5580CBC1C148672B73408 SYS A745B858D1A678CF3E6253BDA11D33A8A567B2CE0D7C59BF264C6E9BB36DFE06 LIB CB86D1F8778E220C6F3F7777C20EC8AA66035FA77609D400CACD65BAB7FDAA31
Далее на ПК по gpu0-trial-20261213/end-to-end/windows-pep-icb/RESULT.md:5 и gmu-owner/RESULT.md:3 установить владельца DRV2, источник общего состояния MC0/SH0/ACV и контракт GraphicsGmuPT. Нужна подтверждённая выдача слота ACTIVE и отображений с возвратом. Без подписи и установки, планшет оставить в Android.

# 2026-12-13 14:14 UTC+4 — 0.7.24, HFI и маршруты CNOC
work/tasks/a650-v0724/RESULT.md, verified.log (round3), reference.log, apss-check/round3.log. ARM64 PASS, модель прошла MMU1 → APSS → DDR → DMA → GMU → HFI → CP → IRQ. В work/runs/fwt4b-post-20261118-hfi-qdata.bin три ACK прежней A003. Новые маршруты проверены только в модели.
SHA256 ZIP 96ABA75AF388A7785D97B7550B82A9AF3877D589AEC2314B6E2AFCED8D250EB9 SYS C8030ED67ED7F81E0EE7AAEFA664E5E40585585A2FB744EEADE836D9A6677D09 LIB AFC1371CEB9F0BCFFF14BCEF4940BB429C70CE512B53CF65EA0A16D01B6E044B
Дальше на ПК проверить путь выдачи APSS ACTIVE и домена GMU MMU1 в нижнем поставщике v4 по gpu0-trial-20261213/end-to-end/{windows-pep-icb,gmu-owner}. Критерий — подтверждённый источник обоих ресурсов и их возврат без чужих голосов. GPU не подписан и не установлен. Планшет оставить в Android.

# 2026-12-13 14:05 UTC+4 — 0.7.23, запуск модели WDDM до CP и IRQ

Только ПК. Планшет оставлен в Android. В work/tasks/a650-v0723/verified.log:122,164,172–173,210,251,283,379,445 проходят v3, SQE в 17-страничном DMA, два пакета CP, IRQ, потеря GX, повторный старт и остановка после таймаута синхронизации. Проверки WDK ARM64 прошли. Симуляция оборудования и ZAP в tests/mock_platform_owner.h. См. RESULT.md, verified.map:429,451,453,459 и apss-check/round3.log. SYS 56C41A31B69F7AF80B8FB41101A13BD09B1D3E23F752D8EFF92A4F451C84A341. LIB AD7CC547667CDD28BA6DC2F13435E6F18284613A286DD2BE56C580EA94792051. ZIP E766BE452306CA379DB3B56AFC8482818F351B60AB68DBA7D95256D719CEFFDC.

Нужен нижний драйвер GPU0 с действительным владением APSS и MMU1, аппаратный профиль HFI, PIL/ZAP, удержание и запуск CP и подтверждение маршрута GFX. Права не подтверждены, INF остаётся ROOT, не ставить в качестве готового ускорителя. Следующий критерий — реальный источник выдачи ресурсов, затем физический draw/readback с повтором после сна. Без подписи, загрузки или установки. Тач остаётся исходным.

# 2026-12-13 13:57 UTC+4 — GPU 0.7.22, APSS и MMU1

Только ПК. Планшет оставлен в Android. Собраны минипорт и статическая библиотека нижнего драйвера. В work/tasks/a650-v0722/verified.log:122,152,189,230,236,262,358,423 прошли модель интерфейса v2, MMU1, APSS, DDR, DMA, GMU, инициализация HFI, освобождение, 4097 IB и WDK. См. verified.map:91–97, apss-check/round3.log:8,14, RESULT.md, APSS.md. SYS 91A6CCB56B2862F4C1B97017EEFD595465ADADCE6C9C4C6A52360329091C3E8B. LIB AF2622BD7A15B16A4386ACDB5077534FE87FCAF7389A1E44DDD1EF6038C04BC5. ZIP 0CF5C8BE13D31F04D5C01EF0D36C5D8CF047742D5BB24779CAC433C6562D9A78. Без подписи и установки.

Следующий шаг — интеграция ElishPlatformOwner.lib в нижний драйвер при подтверждении источника эксклюзивной резервации APSS и прав MMU1. Архивные данные work/tasks/gpu0-trial-20261213/end-to-end/{windows-pep-icb,gmu-owner}/RESULT.md этих прав не устанавливают. Нужны фактические ACK, отображения GMU и flush, IRQ, SQE/ZAP, физический draw/readback. Тач и загрузку не повторять.

# 2026-12-13 13:40 UTC+4 — GPU 0.7.21, получение профиля через PnP

Только ПК, планшет оставлен в Android. В work/tasks/a650-v0721 заменена заглушка ElishRuntimeForPdo. AddDevice запрашивает собственный интерфейс v1 по PDO, профиль удерживается до RemoveDevice. Отдельный обработчик нижней стороны собран в OBJ, в SYS минипорта не входит. См. RESULT.md, verified.log:122,140,177,218,224,250,272,409 и verified.map:74–75,170. Тесты с имитацией транспорта, ARM64 и WDK прошли. SYS 26F9DD189A795288C5DC5236761EDFF8882AD1834ACFD5264A60DAB323578A8D. ElishA650Render-0.7.21-offline.zip SHA256 EC74D48FD58765D17EDE9FD56812760CF7119DDEFAE9B020FD5FAF1A832409A8. Без подписи и установки.

Следующий шаг — нижний драйвер с подтверждённым владением APSS/TCS и MMU1 для того же GPU0 PDO. Проверить выдачу действительного профиля, удержание питания и DMA до Stop и снятие ссылок при Remove. Нужны IRQ, SQE/ZAP и физический draw/readback. Сведения о прежних интерфейсах в work/tasks/gpu0-trial-20261213/end-to-end/CHAIN.md и gmu-owner/RESULT.md. Не повторять установку тача или перезагрузку.

# 2026-12-13 13:34 UTC+4 — GPU 0.7.20 и питание, тач остался исходным

Пользователь оставил планшет в Android, продолжать GPU на ПК. Не повторять запись или загрузку. В work/tasks/a650-v0719/RESULT.md проверен раздельный подсчёт LLCC и EBI. В work/tasks/a650-v0720/verified.log:123,141,176,192,217,248,403 прошли тесты APSS, отказов CX/AHB до и после GX, 4097 IB в модели и WDK ARM64. SYS 9363E78E80078DB4024DA7224C078D97BF17285709CE0A74F5F1DB06FC5BF084. ElishA650Render-0.7.20-offline.zip SHA256 6B399DBED398D6066857E8073B402BE89F00BDDC6E7BF9825C7E84D33A939A05. Без подписи и установки GPU. См. RESULT.md, topology.log, ../gpu0-trial-20261213/end-to-end/CHAIN.md относительно каталога версии. Следующий шаг — реальный поставщик для src/a650_resource.c:10 с эксклюзивным APSS, подтверждённым CX/AHB и привязкой MMU1. Затем IRQ, SQE/ZAP, draw/readback на физическом адаптере и после сна.

Тач ELISH_SERIAL elish. Резерв work/tasks/nvtbb-preflight-20261213/20261213-132139/nvtbb.sys F7A67612EF4EBF45CA0EB9F056335AFBFB909DA1EA263E9472D53A7330A2003E. Панель 1, mshidkmdf. SYSTEM не распространять. В work/tasks/nvtbb-d0-20261213/round1.log проверены D0 и WDT/HID. После ревью подписан work/dev/signed/nvtbb-d0-20261213.sys 551D76D657AAA59765FEA87128198082FEE585584E9879D7606DCAD5B82E11A2, обе подписи Valid. Попытка установки до записи остановлена из-за кэша NTFS при rw,norecover, UNMOUNTED. См. INSTALL-RESULT.md, install.log, auth-pair.log, pe.log. При возврате к тачу потребуются полное выключение Windows и новый допуск.

# 2026-12-13 13:18 UTC+4 — Novatek recovery и ElishA650Render 0.7.18

Только ПК. Обе сборки без подписи и установки, к планшету не обращались. В work/tasks/nvtbb-recovery-20261213/round3.log:1–4,13 прошли тесты WDT, прерывания загрузки и повторной доставки HID, 108 синтетических циклов и ARM64 KMDF. SYS 1775C9E08D54306CEC55F2DDC53B71D9948446926BE28C90994C4B1493120198. См. RESULT.md и bundle.log. База nvtbb-atomic отличается от прежнего установленного драйвера. На железе отдельно проверить отпускание нескольких контактов, сон, журнал HID и WDT на BasicDisplay после допуска и проверки отката.

В work/tasks/a650-v0718/verified.log:104,137–138,169,190,221,377 проверен путь ElishAcquireA650Port с тестовым поставщиком до очереди HFI и fence, отдельно модель CP, ARM64 WDK. См. verified.map:86,89,440–441, RESULT.md, bundle.log. SYS 90A94CC67D0B4AF997416EDD7E8C4EA6CD7C22168A721F6938236B4AF7E15CB0. Реальный профиль по-прежнему отсутствует в src/a650_resource.c:10. Для продолжения нужен подтверждённый владелец APSS и доменов MMU1, резервирование ресурсов и завершение ZAP/SQE/IRQ. Не считать успешную работу очереди в модели доказательством запуска GPU.

# 2026-12-13 13:06 UTC+4 — тач Windows и ElishA650Render 0.7.17

В Android пользователь подтвердил рабочий тач. По отдельному допуску проверены elish ELISH_SERIAL и два журнала с win, ro,norecover, после чтения подтверждено UNMOUNTED. См. work/tasks/touch-20261213/RESULT.md, events.log и 20261213-130441/nvtbb.log:8104–8106 (SHA-256 22B7B6FCB6E40783D466456791B3C5F765579C1DB70741CA73D24BFEF242A54E). Как минимум 100 перезагрузок прошивки сенсора за сеанс, точный момент потери ввода неизвестен. В следующей отдельно разрешённой Windows проверить опрос, WDT и HID до/после сна на BasicDisplay отдельно от GPU.

В work/tasks/a650-v0717 прошли verified.log:104,131,152,180,204,360 и проверка 77 файлов. В verified.map:82–89 есть модуль платы, WDK GMU и DDR. SYS 2E85B36059983A4E24AD8067651ECB318B71C9C29C6D7A90B7416795F0E57358. ZIP 1bdf2107708de675af5a19c1bebd1783981eb505cd3058410c25a40399b2ced8. Только ПК, без подписи и установки. src/a650_resource.c:9,104 не выдаёт аппаратный порт. См. RESULT.md. Требуются подтверждённая резервация APSS, активные CX/GX и домены MMU1 от реального владельца. До подтверждения не подключать частный объект Qualcomm к HAL.

# 2026-12-13 12:46 UTC+4 — ElishA650Render 0.7.16

В work/tasks/a650-v0716 на основе 0.7.15 прошли round3.log:120,127,146–147,167,201,350 и проверка 70 файлов ZIP. В модели WDDM подтверждение DDR предшествует DMA, адреса ADL и GPU различны, запуск дошёл до CP. Повтор Stop проверен при отсутствии токена и позднем ACK. См. RESULT.md, providers.log, bundle.log. SHA-256 SYS 9F954C9C0591B5BA42CCC1AC43DF2F679AF43ED9692D684F90D509A1F93D51F7, ZIP c98c707011c84835c20e9a2203fea9cda0a66b7a0e16bb4e69073e153640869e. Без подписи, установки и обращения к планшету.

В архиве 0x101 пусты все 12 списков Providers, момент регистрации неизвестен. Flags=2 требует завершения со стороны драйвера. src/a650_resource.c:9,104 по-прежнему закрывает запуск. Следующий шаг — подтвердить единственного владельца APSS/DDR и доменов MMU1 по work/tasks/gpu0-trial-20261213/end-to-end/CHAIN.md и gmu-owner/RESULT.md. Требуются подтверждение питания и отображений с IOTLB до CM3, затем ZAP, IRQ и аппаратный draw/readback. Последний сохранённый тест QCDX дал Code 43, BasicDisplay восстановлен по gpu0-trial-20261213/RESULT.md.

# 2026-12-12 22:05 UTC+4 — ElishA650Render 0.7.13

Уборка ПК 2026-12-13 10:40 UTC+4. В vm-smoke удалены 559 проверенных дубликатов диапазонов ISO. 11 дисков старых опытов QEMU перенесены в archive/tasks-cleanup-20261213, Verify OK по SHA-256. Перед повтором старых режимов см. README.md в архиве. Планшет не трогали. Следующий шаг по драйверу сохранён ниже.

В work/tasks/a650-v0713 проверены GPU0.PMCL из live-dsdt.dsl:68751 и события DxgKrnl 222/223. Пять ETL, семь снимков, 12 GUID и 27 состояний совпали. Везде дисплей 0 F0, графика 1 F1. Тестовая зависимость 0 от 1 убрана. См. RESULT.md, power.log, round3.log:115,134,332, bundle.log и extracted.log. WDK ARM64 PASS, после распаковки 84 хеша. Планшет не трогали.

Далее подтвердить значение Flags=2 и контракт завершения F-state, отдельно установить Providers и отображение узлов render-only. Не переносить карту монитора QCDX. src/a650_resource.c:4,104 оставляет аппаратный запуск закрытым. В ETL с Code 43 не найдены события 222/223.

# 2026-12-12 21:49 UTC+4 — ElishA650Render 0.7.12

В work/tasks/a650-v0712 реализованы запросы компонентов и синхронный обработчик F-state. SSD3 содержит 12 компонентов и 27 записей состояний. Тестовый профиль задаёт искусственные GUID и зависимость 0 от 1. См. RESULT.md, round3.log:115,134, pair.log, bundle.log, extracted.log. WDK ARM64 PASS, после распаковки сверены 72 хеша. Без установки и обращения к планшету.

В src/a650_resource.c:4 профиль отсутствует, строка 104 блокирует запуск. Далее искать подлинные GUID и зависимости GPU0 в сохранённых данных, проверить порядок регистрации до Active и требования DRIVERCAPS. Не включать SupportRuntimePowerManagement по результатам модели.

# 2026-12-12 21:31 UTC+4 — ElishA650Render 0.7.11

В work/tasks/a650-v0711 добавлена привязка CX к Active/Idle WDDM. В тестах регистрация и вызовы Dxgkrnl моделируются. См. RESULT.md, round3.log:133–134,182, bundle.log и extracted.log. WDK ARM64 PASS, проверены 72 хеша и повторный запуск после распаковки. Без установки и обращения к устройству.

Далее проверить состав и зависимости компонентов GPU0, реализовать публикацию в src/wddm_render.c:244 и обработку F-state. Не считать компонент 1 источником GX или владельцем MMU1. Проверить порядок регистрации относительно запуска. src/a650_resource.c:96 остаётся закрыт до реализации аппаратного порта.

# 2026-12-12 21:22 UTC+4 — ElishA650Render 0.7.10

В work/tasks/a650-v0710 проверены удержание питания до снятия отображений GMU и повторная остановка после частичного отказа. См. RESULT.md, round3.log:130–132,325, bundle.log и extracted.log. ARM64 WDK PASS, после распаковки сверены 72 хеша и повторены тесты WDDM. Сборка только для разработки. Планшет не трогали.

В src/a650_windows_io.c:306 реализован учёт ссылок. Поставщик пока модельный. Далее сверить компоненты CX/GX и владельца MMU1 по сохранённым данным GPU0, затем подключать поставщика через аппаратный порт. Не снимать ограничение src/a650_resource.c:96 на основании проверки модели.

# 2026-12-12 — ElishA650Render 0.7.9, остановка GMU после ошибки

Рабочая папка `work/tasks/a650-v079`. См. `RESULT.md` и `ElishA650Render-0.7.9-offline.zip`.
В модели воспроизведён ложный успех STATUS_TIMEOUT. Теперь запуск прерывается до HFI. Если снятие отображений не удалось, сохраняем питание и ресурсы до успешной остановки GMU. Повторный старт до очистки заблокирован.
ARM64 WDK и модель WDDM прошли проверки. После распаковки сверены 73 хеша и повторены тесты ресурсов и WDDM.
Далее реализовать удержание CX/GX в F0 и питание MMU1 до снятия последнего отображения. Нужны аппаратный провайдер, IRQ, возможности WDDM и UMD. ROOT, StartDevice закрыт, без подписи и установки. Планшет не трогали.

# 2026-12-12 — ElishA650Render 0.7.8, продолжаем свой драйвер

Владелец уточнил направление. Ранее аппаратный GPU запускался с артефактами, поэтому пишем драйвер с нуля. Строка «640» в INF не определяет модель. Не продолжать ветку установки QCDX или замену PIL по прежнему плану.

[Результат](a650-v078/RESULT.md), [архив](a650-v078/ElishA650Render-0.7.8-offline.zip), [проверка распаковки](a650-v078/extracted.log). В 0.7.8 добавлены диагностика назначенных ресурсов через PDO, проверка удержания GX при работе и остановке, обработка недоступного статуса IRQ. Прошли WDK ARM64, модель 4097 IB, 33 отрицательные проверки ресурсов и 256 кадров отдельного DOD на ПК. Сборка не подписана. ROOT не владеет GPU0, реальный StartDevice закрыт.

Следующий источник данных — [утилита ARM64](a650-v078/resource-check/resources-arm64.exe) для чтения текущих Raw и Translated по одному PDO без установки KMD. Требуется отдельный допуск на Windows планшета. Нет подтверждения вектора, владельца F0 и домена GMU. Приоритет на ПК — адаптер платформы с реальным владением питанием, MMU1 и освобождением при отказе. Сохранить BasicDisplay. Аппаратных действий в этом этапе не было.

# 2026-12-12 — A650, проверка ICB и двух профилей PIL, Android

[Итоги и ограничения](a650-profile-1212/RESULT.md). С разрешением только на чтение ELISH_SERIAL подтверждены три хеша драйверов и профиль PIL 8 декабря. SYSTEM после сбоя имеет разные счётчики, до и после разбора LOG1/2 в памяти ПК PIL совпал. Непрерывность журнала не подтверждена. UNMOUNTED, устройство не изменено.

Базовый qcpep запрашивает отсутствующие в массиве AOP SN14 и SN15. Обе модели PIL и откат прошли на временных копиях SYSTEM. Историческая совпала по трём записям с E4, где ZAP прошёл и затем остался Code 43. Альтернативная сохраняет VENUS и исключает пересечение с SPSS только в расчёте. Не разворачивать. Дальше проверить чистый SYSTEM, владение резервом и PIL отдельно от ICB. Аппаратный D3D11 и причина 0x109 остаются открыты.

# 2026-12-12 — вечерний 0x109 получен, Android

[Новый дамп и сравнение](a650-109-evening/RESULT.md) PASS. 20:03:08.348 Dubai, через 28:19 после BasicDisplay. Arg3=6, Arg4=0x18, QCDX выгружен. Повторный сбой qcpep+F3E8C во время IopDumpCallAddPagesCallbacks при чтении 0x188. Первичный источник 0x109 не установлен. После ручного перезапуска Android, чтение ro,norecover и размонтирование проверены. Windows повторно не запускалась.

По [Code 43](a650-icb-match/RESULT.md) совпадают 50 событий QCDX основного потока, вероятен нулевой H+15DC, подтверждённый на 011E. В архивном guarded 0x101 впервые проверены в одном H единица, 640 байт таблицы и пять ответов HFI со статусом 0. Затем SecureUcodeLoad C0000001. Не смешивать с 0x109. Далее разбирать исходную причину 0x109 по имеющимся дампам отдельно от вторичного сбоя.

# 2026-12-12 — новый 0x109 после вечернего прогона

Пользователь сообщил BSOD 100%, разрешил получение дампа. [План](a650-109-evening/SPEC.md). До этого [сопоставлены две трассы QCDX и дамп 0x101](a650-icb-match/RESULT.md). На 011E ноль H+15DC подтверждён, на 0D1E совпали 50 событий без прямой метки. В аварийной сборке guarded ICB флаг 1 и пять подтверждённых ответов HFI, затем отказ SecureUcodeLoad. Не повторять аварийный прогон.

# 2026-12-12 — p2j, инициализация блока 0 и буферы GMU

[Проверка и ограничения](a650-etw-engine/RESULT.md). PASS. Хеш 30D72E11 совпадает с модифицированным p2j. На 011E подтверждена цепочка E91 → 1574 → 15DA → 3E8 → 4BF → 3299 (индекс 0) → 86D. В 0D1E порядок шести освобождений совместим с этой цепочкой, точный выход не записан. Для ветви child0 с перенаправлением в 0x355740 объявлен INTERNAL.

Следующая проверка на ПК — установить принадлежность 0x60009000 вызову 0x2BCCC4 по другим сохранённым трассам, сопоставить окно 344 мкс с первыми HFI и возвратами в 0x2BCD74–0x2BD0D4. На 0x2BCE08 вызывается KeReleaseSemaphore. Не считать 0x2703 фатальным сам по себе. Планшет не затрагивался, разрешение прошлого прогона использовано.

# 2026-12-12 19:46 Dubai — декодированы события освобождения QCDX

[Разбор и проверка](a650-etw-code/RESULT.md) PASS. В 1002/1003 записано младшее слово адреса. Ноль принадлежит объекту 0x8000000000. В 1003/1001 виден путь освобождения POST за 105,7 мс до возврата StartDevice. 1701 и 1703 принадлежат разным рабочим потокам перед KeWaitForMultipleObjects. Причина C0000001 пока открыта.

Далее на ПК проверить, какая ветвь создаёт группу из шести объектов 0x8000000000–0x8000022FFF и какие выходы из 0x29BA78 совместимы с порядком их освобождения. Сопоставить 0x29BEE4 и 0x29C774 с другими выходами, не считать исторический 0x310D подтверждённым. Допуск на устройство использован.

# 2026-12-12 19:41 Dubai — ETW связала StartDevice C0000001 с Code 43 на REV_0D1E

[Отчёт](a650-etw1212/RESULT.md). Одна разрешённая попытка использована. EL boot 19:26:40.9643130 +04, pep12c временно, QCDX 30D72E11. DxgKrnl 138/139 за 292,957 мс, через 0,5391 мс PnP 830 с 43, затем 860 QCDX 0 → 43. Kernel-Power 506 до переключения. Буфер 0x9C000000 и размер 0xFA0000 совпали с E1ck, режим панели и причина внутреннего отказа открыты. BasicDisplay восстановлен в 19:34:49, проверен, задача и временные файлы удалены. Новых действий на планшете без допуска не выполнять.

Далее офлайн разобрать в точном образе провайдер be491bba, события 1000–1003, 1701/1703 и путь к освобождению POST в [raw.log](a650-etw1212/raw.log#L52). Отделить сворачивание после ошибки от причины. Не переносить выводы 011E на эту ревизию без сверки.

# 2026-12-12 19:19 Dubai — QCDX остановлен до команды возврата

[Проверка](a650-poststart/RESULT.md) PASS. Два опроса GPU0 показали 43 до установки BasicDisplay. У QCDX уже Stopped, DN_STARTED сброшен. Малый дамп не дал времени выгрузки или журнала PnP. Уточнение к предыдущей записи — по записи сессии etwprep не дошёл до старта ETW. Поиск ETL этого запуска в локальных архивах завершён. Следующий недостающий источник — трасса с начала привязки до первого 43 с ProblemStatus и событиями DxgKrnl. Старые сценарии привязаны к завершённой загрузке. Для нового запуска нужен отдельный допуск. Только ПК.

# 2026-12-12 19:15 Dubai — питание GMU и окно Code 43

[Расчёт и хронология](a650-hfi-power/RESULT.md). PASS на ПК. Для 12 снимков H расчёт QCDX даёт IFPC off и сохранение исходного NAP. Фактический NAP неизвестен. В декабре между PnP 410 QCDX и началом возврата к BasicDisplay прошло 8,994 с. В дампе 0x109 QCDX уже выгружен. Дальше искать в сохранённых трассах первой загрузки 15:25:45 события GPU/PoFx за 16:16:23.555–16:16:32.549 Dubai, отдельно от ноябрьских HFI. Доступа к устройству не было.

# 2026-12-12 19:04 Dubai — HFI 0x26 проходит в FWT2A при тех же байтах Q0

[Отчёт](a650-hfi-idle/RESULT.md) и [проверка](a650-hfi-idle/evidence.log) PASS. R9 и FWT2A совпадают по 4016 байтам Q0 до 0x26 включительно и 608 байтам Q1 до 0x25. Последний PREPARE_SLUMBER — 0x17, перезапуск перед 0x18. Перед 0x26 повторного цикла в сохранённой истории нет. В FWT2A приём 0x26 прошёл после 12,685 с между RX, в R9 между публикациями 14,715 с. Время остановок KD не отделено.

Дальше проверить автономное управление питанием и доступность уведомлений при простое без PREPARE_SLUMBER, используя [наблюдения R9](a650-hfi-irq/RESULT.md) и [FWT2A](gmu-fwt1-20261117/HFI-FWT2-ANALYSIS.md#L41). Не выводить порог по двум разным прогонам. Причина Code 43 и 0x109 не установлена.

# 2026-12-12 18:57 Dubai — HFI1R9, разрыв между публикацией 26 и наблюдаемым приёмом

[Отчёт](a650-hfi-irq/RESULT.md) и [проверка](a650-hfi-irq/evidence.log) PASS. В R9 сопоставлены 36 входов IRQ с чтениями и ответами, в том числе 18 публикаций хоста. Для 0x26 есть Q0, waiter и 497, но нет видимой метки IRQ или RX. У слота 29 старое время. Повторное чтение после 0x25 видело пустую очередь. FWT4B дал 59 пар маркер/RX и три запроса без RX. Только ПК.

Далее проверить, что видно о переходе в простой между 0x25 и 0x26 по [строкам 390–397](../runs/hfi1r9/live/kd-through-capture.log#L390), и сравнить с рабочими паузами по той же шкале времени. Доставку уведомления и исполнение GMU после 0x26 архив не подтверждает. Code 43 и 0x109 открыты.

# 2026-12-12 18:47 Dubai — GMU, четыре пропуска приёма HFI до повторного старта

[Отчёт](a650-gmu-progress/RESULT.md) и [сверка](a650-gmu-progress/evidence.log) PASS. В AS1, FWT4A ×2 и RET1 между приёмами GMU пропущены 15 номеров с 497/C88. После последнего ACK видны 10D, 26/3000 и 23/A, далее маркер старта и приём ID 3. В контролях за той же последовательностью 108 раз сразу следовал новый приём. По 0xA нельзя диагностировать зависание. Охвачены также вложенные архивы HFI1R8 и R9. Только ПК, без изменений драйверов.

Далее проверить путь от публикации Q0 до входа в обработчик по меткам R9 и FWT4B, отдельно оценить полноту последней записи по [logger-review/raw.txt](gmu-fwt1-20261117/logger-review/raw.txt#L128). Нет независимой метки исполнения CM3 в паузе. Связь с Code 43 и 0x109 не установлена.

# 2026-12-12 18:41 Dubai — HFI, ожидание 1 с и граница Q0/Q1

[Отчёт](a650-hfi-timeout/RESULT.md), [проверка](a650-hfi-timeout/evidence.log) PASS. В 10 различных снимках 22 запроса ID 30 в Q0. 15 совпали с 497/C88, ещё 6 с остановкой до записи 497, AS6 подтверждён только прежним отчётом и снимком очередей. Предыдущий ACK содержит точный заголовок предыдущего запроса. E1cw seq 39–3B подтверждены как 497/C88, данных Q0/Q1 для них нет.

Далее сравнить последние успешные голоса и состояние GMU в AS6, FWT3C и RET1, начиная с [AS6](onedisplay-20261116/RESULT-AS6.md#L15). Проверить, есть ли свидетельства остановки чтения Q0 при продолжении других операций GMU. Code 43 и 0x109 открыты, только ПК.

# 2026-12-12 18:33 Dubai — E1cw, fence 0x729 и два эпизода зависания

[Отчёт](a650-fence/RESULT.md) и [проверка](a650-fence/evidence.log) PASS. [E1cw seq 39860](../runs/e1cw-brk-ring.txt#L246) даёт F+0=0x729 через 4,32 мкс после записи CP, затем SMMU 0x402 и через 2,247 с 0xAFB 729/728. В последнем эпизоде E1cu/E1cv/E1cw от первой записи последней тройки 0x497 до 0xBD3 проходит около 0,5 с, до 0xAFB — 7,51–7,55 с. Только архивы ПК.

Далее проверить таймеры и ожидание ответа HFI вокруг QCDX+0x2BEC5C, связать запросы с ответами той же загрузки. Для первого эпизода нужны команды и отображения именно 0x729, в R0/R1 их нет. Code 43 и 0x109 открыты.

# 2026-12-12 18:19 Dubai — GRAPHICS и сброс движка разделены

[Отчёт](a650-active/RESULT.md) и [проверка](a650-active/evidence.log) PASS. PMCL определяет компонент 1 как GRAPHICS, в E1y это ENGINE NodeIndex 0. Для этого узла ветка 0x143D не подходит. В E1cw 0x79F относится к DdiResetEngine. Лимит CA исчерпан до ForceActive. Флаг +0x42D0 включается по PREPARE_TO_START и не гарантирует F0. Только локальные архивы.

Далее проверить причину ожидания до [сброса E1cw](../runs/e1cw-brk.log#L16) по кольцам и fence, поискать прямой снимок +0x6F8 и подтверждение 0xE17/0xE40 в согласованном прогоне. Причина Code 43 и 0x109 открыта.

# 2026-12-12 18:12 Dubai — архивные запросы F0 компонента 1 подтверждены

[Разбор](a650-fstate/RESULT.md) и [проверка](a650-fstate/evidence.log) PASS. e1cx-kd.log:225–444 содержит семь запросов 1/F0, fwt4a-20261118-kd.log:3780–3782 подтверждает вызов из dxgkrnl. QCDX может уведомить о завершении и при ошибке. Срабатывание этой ветки при Code 43 не установлено. Только ПК, v0.7.7 без изменений.

Далее определить поля записи 1 на QCDX+0x281710, источник флага ctx+0x42D0 на 0x7F94 и парные вызовы Active/Idle. [Ограничения](a650-fstate/RESULT.md) сохраняются для a650-v077/src/a650_resource.c:76–88.

# 2026-12-12 18:01 Dubai — A650 v0.7.7 проверяет GX перед запуском CP

См. [отчёт](a650-v077/RESULT.md). На модели при GX_OFF v0.7.6 выполнила 7 записей GPU и отправила 2 пакета. v0.7.7 остановилась с тайм-аутом до записей и пакетов. run1.log и build1.log прошли. Сборка ARM64 без подписи. Планшет не трогали.

В архивном e1cx-deadlock-worker.log GPU0 D0 при компоненте 1 в F1. Далее офлайн проследить запрос F0 и удержание питания в пути QCDX/WDDM, установить владельца MMU1 и проверить наличие пары исходного и переведённого IRQ. Реальный StartDevice остаётся закрыт. Связь с Code 43 и 0x109 не доказана.

# 2026-12-12 17:55 Dubai — QCDX использует 55BECA03 для LTVR

[Результат](a650-pep-id/RESULT.md), [проверка](a650-pep-id/evidence.log) и [ссылки](a650-pep-id/refs.log). В QCDX начальное состояние и PEPLTVRGFXRestrictionCB обновляют одно поле, влияющее на выбор индекса HFI ID 30. На загрузке 12 декабря EnableLTVR=1, активность ограничения неизвестна. Причина Code 43 и 0x109 не установлена. Только статический анализ на ПК, текущая сборка v0.7.6 не изменялась.

Далее проследить переход GPU0 COMPONENT 1 F0 по clean-install-20261206/gpu-ssh/live-SSD3.dsl:228–309 и сверить с условиями готовности GX. Отдельно нужен контракт владельца MMU1. 55BECA03 не считать подтверждением питания или отображений. Аппаратный порт по-прежнему останавливается в a650-v076/src/a650_resource.c:76–88.

# 2026-12-12 17:48 Dubai — A650 v0.7.6, проверка регистрации MMU1 и PEP0

[Результат](a650-v076/RESULT.md). [Пять архивов из шести](a650-provider/hives3.log) подтверждают класс 9833C712 у MMU1/qcsmmu и два класса у PEP0/qcpep. [GUID](a650-provider/verify.log), [тесты](a650-v076/run1.log#L90), [сборка ARM64](a650-v076/build1.log#L149) PASS. Диагностика доступных ссылок добавлена, проверена на модели. Без устройства и подписи.

В a650-v076/src/a650_resource.c:76–88 остаётся STATUS_NOT_SUPPORTED. Далее установить назначение 55BECA03 по локальным определениям и проверить наличие версии и контракта функций для CX/GX и отображений GPU/GMU. D76C связан с interconnect, не считать его интерфейсом всех доменов. Регистрация не доказывает включение. Для GFX REV_0D1E всё ещё нет raw/translated. Code 43 и 0x109 открыты.

# 2026-12-12 17:38 Dubai — A650 v0.7.5, RPTR и ошибки CP на модели

[Отчёт](a650-v075/RESULT.md). [До](a650-v075/before.log#L94) ошибка CP в простое скрыта, IB 7 получил 0xC0000185. [После](a650-v075/run1.log#L93) проверены отказ опроса, задержки RPTR, тайм-аут без публикации, повтор с тем же токеном и 4097 IB. [ARM64 PASS](a650-v075/build1.log#L149). Бюджет 100 мкс выбран для модели. Без устройства, подписи и KD.

Следующий приоритет — аппаратный порт a650-v075/src/a650_resource.c:40–51. Сверить локальные определения интерфейсов питания CX/GX и доменов GPU/GMU с [найденными поставщиками](a650-map/abi/RESULT.md). Для GFX REV_0D1E отсутствует [пара raw/translated](a650-map/irq/RESULT.md). Не считать результаты модели объяснением Code 43 QCDX или 0x109.

# 2026-12-12 17:34 Dubai — A650 v0.7.4, поздний fence на модели

[Отчёт](a650-v074/RESULT.md). [До](a650-v074/baseline.log#L104) после одного IRQ и поздней записи получен 0. [После](a650-v074/run3.log#L104) fence 71, одно уведомление, один QueueDpc. 4097 IB и [ARM64](a650-v074/build2.log#L149) PASS. После слишком раннего DPC нужен последующий DDI или IRQ. Только ПК, без подписи, KD и планшета.

Аппаратный блокер в a650-v074/src/a650_resource.c:40–51. Установить интерфейс владельца CX/GX и доменов GPU/GMU, подтвердить переведённые ресурсы GFX REV_0D1E. Для модели проверить отставание RPTR после завершения по a650-blindspots/probe-candidate.log:9 и a650-v074/src/a650_engine.c:246. Код 43 QCDX и 0x109 остаются открыты.

# 2026-12-12 17:15 Dubai — A650 v0.7.3, владение очередью WDDM на ПК

[Отчёт](a650-v073/RESULT.md). [До](a650-v073/baseline.log#L68) посторонний PDO принят как контекст. [После](a650-v073/run3.log#L70) пройдены смена владельца, перекрёстные вызовы двух моделей с одинаковым VA, HFI и 4097 IB. [Сборка ARM64](a650-v073/build1.log#L149) PASS. По одному контексту на адаптер. Устройство, подпись и KD не трогали.

Далее для реального запуска установить контракт владельца питания CX/GX и доменов GPU/GMU в a650-v073/src/a650_resource.c:40–51 и подтвердить переведённые ресурсы GFX для REV_0D1E. Офлайн проверить задержку записи fence после IRQ по a650-blindspots/probe-candidate.log:8 и a650-v073/src/a650_engine.c:298. Причины Code 43 и 0x109 остаются открыты.

# 2026-12-12 17:09 Dubai — A650 v0.7.2, профиль HFI проверен на ПК

[Результат](a650-v072/RESULT.md). [run1.log:86,102,132](a650-v072/run1.log#L86) PASS для шести команд FWT4B, четырёх невалидных планов, 24 отказов и повтора, 4097 IB на модели. [build1.log:149](a650-v072/build1.log#L149) ARM64 PASS. Без подписи и обращения к устройству. Code 43 QCDX и 0x109 остаются открыты.

Первый аппаратный блокер в a650-v072/src/a650_resource.c:40–51. Установить контракт владельца питания и GPU/GMU SMMU, проверить наличие пары raw/translated GFX на REV_0D1E. Для офлайн WDDM следующий тест — отличать контексты при одинаковом VA в src/wddm_render.c:285. Не переносить старые таблицы FWT4B в драйвер. Журнал предыдущих прерываний сохранён в a650-map/RESULT.md.

# 2026-12-12 17:03 Dubai — A650 v0.7.1, воспроизведение очереди на ПК

[Отчёт и журнал прерываний чата](a650-map/RESULT.md). Актуальный кандидат в a650-blindspots, [diff](a650-blindspots/v071.diff). [23 группы ACK](a650-map/check.log), [6 команд и ответов через a650_hfi.c](a650-map/replay.log) PASS. Планшет не опрашивали. Причина Code 43 QCDX и 0x109 открыта.

Далее на ПК проверить этапы до START с отказом каждой команды вместо выдачи sequence в a650-blindspots/tests/mock_a650_hardware.h:130. Для реального порта a650-blindspots/src/a650_resource.c:40–51 нужны поставщик питания и доменов и подтверждённая маршрутизация IRQ. См. [ABI](a650-map/abi/RESULT.md), [IRQ](a650-map/irq/RESULT.md). При повторном прерывании дополнить журнал наблюдаемых событий.

# 2026-12-12 16:43 Dubai — A650 v0.7 и проверка UEFI E190, только ПК

[Отчёт](a650-v07/RESULT.md). Планшет не опрашивался. Последнее сообщение о состоянии — Android. Никаких установок, подписи и правок UEFI. QCDX Code 43 подтверждён в qcdx-0d1e/switch.log:14–17. Первопричина 0x109 не установлена. В обоих дампах qcpep падает вторично в AddPages, архивные SYSTEM дают AutoReboot=0. См. a650-v07/crash/RESULT.md и ib-history/RESULT.md.

v0.7 изолирована в work/tasks/a650-v07. На прежнем коде before.log:99 второй IB занят после IRQ. Исправлены retirement, границы токена, CM3/HFI, GMU idle и WPTR. tests3.log:83–104,130 и build3.log:150 PASS, включая 4097 IB на модели. Реальный порт src/a650_resource.c:40–51 останавливается до движка, INF:14 ROOT. Подмена порта в tests/test_wddm_render.c:237. Пакет для офлайн-проверок.

Точный образ содержит старые дескрипторы GPU_CC и GMU CX, код DXE обращается по 0x03D9… и 0x03D7E574. См. exact-map.log, exact-code.log, uefi-irq/CHECK.json, chain.log. Текстовый gpu-cc-candidate.diff добавляет два окна, проверен только в памяти на двух деревьях. На ПК далее установить, как SEC/DXE формируют итоговые MMU/GCD, проверить наличие интерфейса владельца питания и SMMU с нужным ABI, отдельно сверить доступность raw/translated GFX IRQ. Не считать GSI 0x14C вектором Windows или этот diff исправлением Code 43.

# 2026-12-12 16:25 Dubai — BSOD 0x109 после отката, планшет в Android

Новый захват ETW не начался. Все попытки etwprep завершились таймаутом соединения, повторной привязки не было. Предыдущая сессия завершилась подтверждённым BasicDisplay в 16:16:32.573. Дамп фиксирует 16:19:48.757 +04:00, 196.184 с спустя, uptime 54:04.725. Пользователь подтвердил 100% и ручной ребут в Android. При BSOD автоматического ребута нет, планировщик не работает на синем экране.

В work/tasks/qcdx-0d1e/ получен elish-109-3602b0cd447b.dmp (SHA256 3602b0cd447bbb7c8d69ece222b1f5dff10f53cda1ea616e682119b82fca3c23) из pagefile.sys, разрешённый ADB ELISH_SERIAL /dev/block/sda36 ro,norecover, обе проверки UNMOUNTED в dump.log. analysis.log:61–76,142–144,164–165 — 0x109 P3=6 P4=0x18, QCDX уже выгружен. pep-stack.log:86,115–120 — после подстановки копии qcpep8250.sys с SHA256 из a650-v06/live.log видно KeBugCheckEx → KeBugCheck2 → IoWriteCrashDump → IopDumpCallAddPagesCallbacks → qcpep8250+46408/+f3e8c. Это вторичный путь при записи дампа, не доказательство виновника. Схожий сбой 7 декабря в gpu-wddm-from-scratch-20261206/render-only-arm64/qcdx-kd-rev011e/bugcheck-109-symbols.log. Не смешивать два дампа.

Не продолжать на старом boot ID. Следующий отдельный эксперимент при новом согласовании — контроль той же конфигурации без перехода QCDX с длительностью не меньше наблюдавшегося uptime. Текущий допуск после перезапуска был только на чтение дампа. В ОС и на разделах ничего не менять.

# 2026-12-12 16:18 Dubai — REV_0D1E воспроизведён код 43, BasicDisplay возвращён

EL 26300 boot 15:25:45 +04. Пользователь разрешил один переход после подготовки возврата. work/tasks/qcdx-0d1e/probe.log, tasktest.log, switch.log, verify.log, events.log. Точный узел, oem7.inf QCDX_Inst_MTP_8250.NT, установка rc=0 без перезагрузки. PnP 410 16:16:23.555 со статусом 0, затем фактически CM_PROB_FAILED_POST_START (43), QCDX Stopped. D3D не выполнялся. Нет доказательства конкретного этапа отказа или причины. В окне 16:16:10–55 CodeIntegrity 0, DxgKrnl/Operational недоступен.

Откат DiInstallDevice на display.inf/MSBDA rc=0, PnP 410 в 16:16:32.573, независимо подтверждены BasicDisplay Running и problem 0, пользователь подтвердил изображение и отклик панели. Временная задача удалена, утилита с проверенным SHA-256 45F8D8BD643418DDA02FB046675B9FDD800A5E6299EDEB9ADEAAF8A9CFC122A3 убрана с планшета. Без повторной загрузки, BCD, KD, изменений питания и подписи. Вспомогательные скрипты привязаны к конкретной загрузке, не повторять как есть. Следующий шаг — офлайн подготовить сбор ETW DxgKrnl, QCDX и PnP до следующего согласованного перехода. Существующее разрешение на проверку использовано.

# 2026-12-12 16:03 Dubai — SSH восстановлен, GPU0 REV_0D1E на BasicDisplay

Windows ARM64 EL 26300, boot 15:25:45 +04, планшет 192.0.2.1, ПК .182. Страница передана и закрыта (a650-v06/ssh-page/status.log). После действий пользователя SSH с сохранённым ключом прошёл. С ПК только чтение, драйверы и загрузка не менялись. Разрешения на запись/смену привязки нет.

В a650-v06/live.log все 11 зависимостей present, problem=0 и их службы Running. QCDX Stopped. В driver-choice.log:2–3 REV_011E отсутствует, REV_0D1E присутствует. gpu-resources.log:17–54 показывает display.inf 00FB2006 выше oem7.inf 80D10001 (точный SUBSYS), десять окон памяти без перечисленных IRQ. stack.log подтверждает прежние SHA-256 QCDX, GFXSUC и пять значений qcpep. Нельзя считать это исправлением исторического 43 или доказательством активного Adreno.

Следующий шаг при отдельном допуске — подготовить и проверить возврат именно REV_0D1E на BasicDisplay до изменения привязки. Не применять clean-install-20261206/gpu-ssh/bind-qcdx.ps1:6 для отсутствующего REV_011E. Не менять одновременно питание. Проверка успеха — QCDX на текущем узле, problem=0, вывод на панели и аппаратный D3D в этой же загрузке.

# 2026-12-12 15:31 Dubai — A650 v0.6, Windows разблокирована по сообщению пользователя

В work/tasks/a650-v06/RESULT.md — результаты и границы. Третья сборка ARM64 и тесты прошли (build3.log, tests3.log). Без подписи и установки. src/a650_resource.c:51 сохраняет отказ до получения управления питанием и GMU. Граф AML в deps/gpu0-deps.json, различия исторических копий SYSTEM в deps/comparison.log.

Разрешены временная загрузка и диагностика только чтением SSH. Android ELISH_SERIAL = Adreno650v3, boot.log подтверждает отправку проверенного pep12c через fastboot boot. Слот, разделы, BCD не менялись. Откат временного образа — обычная перезагрузка. EL определился через локальное имя как 192.0.2.1, ключ хоста совпал, publickey отклонён. Сохранённое ограничение .181, ПК .182. Пользователь получил команды ручной смены IP для SSH. После подтверждения проверить SSH с сохранённым ключом, снять collect-readonly.ps1, сверить PnP и события этой загрузки. Код 43 текущей загрузки пока не подтверждён. Не перезагружать по таймауту.

# 2026-12-12 15:08 Dubai — команда разработки A650

Профили .codex/agents/a650-{port,irq,wddm}.toml проверены через tomllib. В work/tasks/gpu-team-20261212 см. SPEC.md, port/RESULT.md, irq/RESULT.md, wddm/REVIEW.md. Координатор повторил port/check.py (23 отказа), irq/build/test_a650_irq.exe (19 сценариев), COFF ARM64 AA64. Патч только во временной копии. База и устройство без изменений.

Далее согласовать заявленную WDDM 2.0 с зависимостью от DMA-функций 2.9 (gpu-wddm-from-scratch-20261206/src/wddm_render.c:309 и a650_windows_io.c:472–476), определить источник роли GFX для translated-списка без предположения о наличии raw. Затем реализовать провайдер порта с откатом (a650_resource.c:41). Сохранить вывод дисплея.

# 2026-12-12 14:59 Dubai — офлайн-проверка GPU0

work/tasks/gpu-start-20261212/RESULT.md и audit.log. Проверены 14 ресурсов, подмена GFX IRQ обнаружена. Сырые данные в clean-install-20261206/gpu-ssh/live-SSD3.dsl:27 и gpu0-live-resources.txt. В gpu-wddm-from-scratch-20261206/render-only-arm64/qcpep-icb-ab/pgcm-gpu-after-rollback.log:14 код 43 у QCDX. Отдельно ROOT-прототип заблокирован в gpu-wddm-from-scratch-20261206/src/a650_resource.c:41. Следующий офлайн-шаг — реализация порта и проверка отката, включая отсутствие GFX IRQ. Для QCDX нужен первый внутренний отказ той же загрузки. Устройство не опрашивалось.

# 2026-12-10 — Windows доступна по сети, SSH отклоняет вход после смены IP ПК

После ввода PIN `el.local` разрешается в `192.0.2.1`. ED25519 совпадает
с сохранённым ключом чистой установки (`desktop-ssh/known_hosts`). SSH для
`localuser` с ключом этой установки вернул `Permission denied (publickey)`.
Журнал настройки sshd и `payload/setup-ssh.ps1` привязывают доступ к
`192.0.2.1`, тогда как Ethernet ПК сейчас получил `192.0.2.1` по DHCP.
Текущий серверный конфиг ещё не прочитан. Нового GPU-лога и debug boot нет.
После восстановления разрешённого SSH проверить GPU0 и свежие события.
Для захвата REV_011E эталон предыдущего успешного прогона — E95616D9.

# 2026-12-10 15:03 Dubai — GPU boot attempt, PIN gate, and reversible cleanup

Проверен и добавлен one-click launcher
`work/tasks/auto-boot-gpu-20261210/boot-gpu-pep12c.ps1`: он принимает только
Android `ELISH_SERIAL`, проверяет SHA-256 GPU UEFI `E190C0B0...FDF` и делает только
`fastboot boot` проверенного `pep12c` образа, без Mass Storage/flash/BCD.
`-CheckOnly` прошёл. Реальный `boot-pep12c.sh` отправил образ `e3a1ea06`
успешно. KD оставался `no_debuggee`, потому что временный debug-loader ещё не
был вооружён; `wait-ssh` 150 секунд Windows не обнаружил. Сейчас ADB и
fastboot пусты — вероятна остановка на Windows PIN/экран входа. BCD, EFI,
DriverStore и Android не менялись. Для продолжения пользователь должен один
раз разблокировать Windows на планшете; после свежего SSH будет создан
одноразовый debug-loader, снят ring и выполнен cleanup.

По автоматическому входу: истинный boot без ПК через Android APK/ранний
selector не готов и не устанавливался. Безопасный готовый вариант — one-click
[redacted]
и отдельного явного решения, не применён.

Очистка ПК выполнена обратимо: 747 старых generated-файлов/кэшей (~86 MB)
перемещены в `archive/build-cleanup-20261210`; `work/tasks`, data, backup,
secrets, runs и SDK сохранены, четыре каталога release-patchers/out возвращены
на исходные места.

# 2026-12-10 14:46 Dubai — Ring/fence accounting hardened offline

В portable A6xx core добавлен bounded per-submission accounting (64 записи):
частичный `retire` теперь двигает `read_pos` и освобождает завершённые слова,
а wrap не затирает незавершённые команды. `a6xx_fence_is_complete` сохраняет
уже подтверждённый completion как нижнюю границу, поэтому старое значение не
откатывает прогресс. Добавлен тест двух outstanding submissions, partial
retire и wrap. `tests/run-tests.ps1` и полный `validate-all.ps1` прошли;
последний результат: `validate-all: PASS (portable tests + ARM64 and AMD64
packages)`. Изменены только `work/tasks/gpu-wddm-from-scratch-20261206/src/a6xx_hw.{h,c}`
и `tests/test_a6xx_hw.c`, планшет/EFI/BCD/Android/подпись не затрагивались.
Хеши исходников и следующие шаги — в отчёте текущего среза. Следующий
безопасный рубеж: независимая сверка portable diff, затем отдельно согласовать
узкий read-only снимок текущего состояния ELISH_SERIAL перед любым GPU bring-up.
Read-only проверка 2026-12-10 после этого среза: `adb -s ELISH_SERIAL get-state`
вернул `device`, `ro.product.device=elish`, Android 15, `slot=_a`,
`sys.boot_completed=1`; `fastboot devices` пуст. Планшет оставлен в Android,
debug/KD и любые записи не запускались.

# 2026-12-08 — GraphicsGmuPT hardware activation traced

The archived Elish GPU0 `GraphicsGmuPT` ACPI record selects CB3 explicitly. Traced the QCDX named-record lookup through target matching, the separate `GmuInternal` suballocation and the engine-mask-1 activation of that page table. v1 `+0xa0` returns an attachment, then `+0xb0` performs the powered hardware transition through qcsmmu RVA `0x17188`. Do not feed the ACPI configuration word directly to either domain creation or attach. Exact runtime flags, GPU power ownership and live validation remain open. Evidence in gpu-wddm-from-scratch-20261206/SPEC.md. No deployment.

# 2026-12-08 — Qualcomm GMU domain attachment ABI traced

Both archived QCOM2509 CTXI tables match. `+0x30` selects GFX group 3 and returns the CB index, provider-owned handle and owner flags. Select CB3/HLOS `0x04` and confirm SID 5 against S2CB. QCDX and qcsmmu agree on `+0xa0` attach and `+0xa8` detach, `+0x120` fixed-IOVA MDL map and `+0x128` unmap. `+0x28` is the SMMU vote and `+0x188` needs a live vote and attachment to flush. Remaining are exact GMU flags and hardware-state readback, single ownership, provider removal and GPU CX/clocks. Evidence and RVAs in gpu-wddm-from-scratch-20261206/SPEC.md. Static analysis only.

# 2026-12-08 — GPU SMMU provider discovery added to ElishA650Render

The new driver requires a unique QCOM2509 provider on the enabled GPU SMMU device interface. The link registration was verified in the archived tablet SYSTEM hive. Confirmed the separate Qualcomm v1 query interface and the IOVA allocation/free ABI from both consumer and provider. The allocation call takes IOVA base, length and flags. The CB3 bind contract, provider lifetime and CX/SMMU power remain open. The mock tests and unsigned ARM64 build passed. The device probe was not exercised live because the tablet did not respond over SSH. See gpu-wddm-from-scratch-20261206/SPEC.md. No tablet writes.

# 2026-12-08 — GMU kernel context and CM3 lifecycle verified offline

Decoded both QCOM2509 class instances in the tablet SYSTEM backup. GPU CB0, GMU user SID 4 / CB2 and GMU firmware SID 5 / CB3 match the Elish DT and vendor INF. New driver boot requires CB3, asserts CM3 reset before mapping and synchronizing ICACHE, dummy, HFI and log, then releases reset only after programming. Stop confirms reset before freeing pages, and retains ownership on cleanup failure. Verified with mocks and the ARM64 build. The active UEFI ACPI inventory lacks IORT. The two installed Qualcomm binaries contain the same interface GUID `{fbf4f730-5d06-4b12-a3e3-83bd94ed1a45}` and native acquisition still needs a real handle, verified route and power ownership. No changes to the tablet or stock drivers. See the SMMU section of the driver's SPEC.md and render-only-arm64/smmu-gmu-registry-map.log.

# 2026-12-08 — ElishA650Render command processor startup verified offline

Scope is the new GPU driver only. The engine now issues CP_ME_INIT and authenticated CP_SET_SECURE_MODE itself after HFI, ZAP load/auth and the SQE-ready callback. It requires a drained ring and idle RBBM after each packet, and rolls back on a 100 ms deadline or CP fault. Host mocks and the unsigned ARM64 render-only package validated. No tablet operation or platform change. The native Windows provider still stops before power or GMU-domain setup in src/a650_resource.c. Remaining for hardware are real platform callbacks, a verified GPU0 ownership/binding contract and the matching D3D user-mode driver. See the new startup section of the driver's SPEC.md.

# 2026-12-08 — PIL profile mismatch confirmed by VENUS and SPSS bugchecks

PGCM rollback verified over SSH after normal Windows boot. Size is 0x0E780000, IPA remains 0x98700000, VENUS remains 0x86E00000, original qcpep hash matches. Audio endpoint and interactive playback call passed. QCDX stopped, Adreno Code 43, no hardware D3D11 adapter. Event 41 from the PGCM trial shows 0x1A / 0x1233, PFN 0x98800 = physical address 0x98800000, exactly SPSS from the MTP profile and inside Windows RAM in the guarded dump. The first memory-return trial failed at VENUS 0x96E00000 by the same mechanism. Two archived Elish SYSTEM hives use a coherent smaller PGCM range and list only ADSP and GFXSUC; the old December 5 snapshot cannot be parsed to tie it to that exact boot. See the root cause section in gpu-wddm-from-scratch-20261206/render-only-arm64/qcpep-icb-ab/RESULT.md. Freeze one-off address/pool tests. Reconcile the entire profile with the Elish reserved map before any further write, including an explicit treatment for IPA which the user asked to leave untouched. EFI, BCD and Android were not written.

Baseline audio endpoint ACPI\ELSH3541\0 and elishwav verified on the tablet. An interactive-session system WAV playback call completed before the change. Archived Elish sound profile ends at 0x8E000000. The trial kept active PGCM base 0x8BD80000 and the existing ADSP range [0x8BE00000,0x8D800000), and changed only PGCM Size from 0x0E780000 to 0x02280000. Host SYSTEM backup was hash-verified and parsed, SHA-256 2F3B63F0D8EFAF2F42B3DBC097AAA8A49CB6E79FD57C6301006E2004880E3365. The tablet reported 0x1A before SSH. Rollback through Mass Storage restored only Size to 0x0E780000 and verified the readback. Waiting for Exit and Windows SSH. After boot, recover bugcheck parameters and compare the PFN with all PIL records. No new memory edits. IPA, EFI, BCD and Android were not written.

# 2026-12-08 — VENUS moved into the Elish reservation; Windows verified

Read-only follow-up after the user confirmed the desktop verified VENUS still reads 0x86E00000, qcPILC and both IOMMU drivers are running, and QCDX remains stopped. The active registry PGCM interval is [0x8BD80000,0x9A500000), which extends beyond the verified Elish UEFI PIL Reserved interval ending at 0x92700000. The archived Elish audio extension explicitly identifies these PGCM bounds as the kona/MTP profile. The archived SLPI plan uses [0x88C00000,0x8E100000), including the historic internal SPSS reservation. Reconcile the source of runtime PIL bounds with the registry profile and compare against the current working audio reservation before any PGCM change. IPA cannot be migrated by replacing its address alone because a 1 MiB reservation at 0x86800000 would cover GFXSUC 0x86820000. No writes or reboot in this follow-up.

The exact E95616D9 temporary UEFI was decompressed and its PIL Reserved record verified at [0x86200000,0x92700000). The Elish VENUS interval [0x86E00000,0x87300000) is inside it and outside the Windows physical RAM runs in the guarded dump. The old VENUS and current SLPI, IPA and SPSS intervals overlap RAM. See pil-venus-memory-audit.log. Retrieved and parsed SYSTEM backup, SHA-256 3403AFFAFE014146F4D906C49DEECC2DF106DD981DEA89661B086BBAD8C5DA4A. Changed only VENUS MemoryAddress from 0x96E00000 to 0x86E00000. Windows build 26300 boot at 11:26 Dubai time, new address and baseline qcpep verified over SSH. PIL and both IOMMU services running; audio and battery PnP OK. Adreno remains Code 43, no hardware D3D11 adapter. The corrected VENUS value remains installed. Its boot-time mapping and codec function are unverified. Rollback uses pil-venus-aba.ps1 Restore, or restore-pil-memory-offline.ps1 -Trial Venus -VenusBackupHash with the same host backup digest. No EFI, BCD or Android changes.

Read-only SSH recovered Event 41 with bugcheck 0x1A, argument 1 0x1233 and PFN 0x96E00. The page translates to 0x96E00000, the exact VENUS address in the live Windows configuration and qcpilEXT8250 INF. The earlier guarded dump places it inside Windows RAM and the Elish DT reserves the video region at 0x86E00000 instead. Audit the live UEFI memory ownership and PIL ranges, then validate a targeted profile correction separately from ICB. The crashing caller and MmAddPhysicalMemory return status are still unavailable. No additional writes in this follow-up.

The dump's pending memory-return range intersects a physical range already present in Windows. Test only PilConfig\DoNotReturnMemoryToHLOS=1 on baseline qcpep. Verified the actual tablet SYSTEM backup on the host, SHA-256 ECD4471AF84A15B5A2A78F78DA6868317605EB0E940E3AB6A5EABC4A17DB0D72. Original value was absent. The scope is one test boot followed by original-absence restoration if PIL, GPU0 and hardware D3D11 do not improve. Undo via pil-memory-aba.ps1 Restore over SSH or restore-pil-memory-offline.ps1 through the verified Windows partition in Mass Storage. EFI, BCD and Android are outside scope.

The verified temporary UEFI entered Mass Storage. The offline rollback removed the only trial value from the Windows SYSTEM hive, read back its absence, unloaded the hive and flushed the volume. Normal build 26300 boot confirmed by SSH at 11:00 Dubai time. The live value is absent, baseline qcpep hash matches, and PIL and both IOMMUs are running. GPU0 remains Code 43 and no hardware Adreno D3D11 adapter was exposed. See pil-memory-offline-rollback.log and pil-memory-restored-boot.log in the qcpep-icb-ab slice. The fresh kernel dump was unavailable.

# 2026-12-08 — PIL boot traces collected and removed; Windows verified

Verified Windows build 26300 and baseline qcpep by SSH after both trace boots. Both AutoLogger registrations were removed and their absence was verified. The primary and WPP ETLs each contain only one system buffer, two metadata records and no PIL payload. From the failing kernel dump, qcPILC had 10 unmapped entries and pending physical memory ranges. One pending range intersects a RAM range already listed by Windows. The exact status returned by MmAddPhysicalMemory still needs capture before any platform memory change. GPU0 REV_011E remains Code 43 and DXGI exposes Basic Render only. EFI, BCD and Android were not written.

# 2026-12-08 — New A650 engine requires ZAP load and authentication

Connected follow-up confirmed normal boot over SSH with original qcpep, PIL and IOMMUs running, GPU0 REV_011E Code 43, and no Adreno D3D11 adapter. Both on-disk ZAP names match the archived image. In the failing kernel dump the E4 GFXSUC tuple was loaded into qcPILC's runtime table, but its mapped flag and virtual address were zero. Verify the PIL memory-return and map stages before changing platform memory. See gpu-wddm-from-scratch-20261206/render-only-arm64/qcpep-icb-ab/RESULT.md.

The A650 render engine now requires ZAP load and authentication after HFI and before programming the CP ring. The two failure paths unwind acquired stages and publish no backend. Offline mock tests and the unsigned ARM64 render-only build passed. See gpu-wddm-from-scratch-20261206/SPEC.md and src/a650_engine.c in that task. The native provider still stops at platform power/GMU domain acquisition. It needs verified platform ZAP load/auth and real SQE bootstrap before hardware or D3D11 validation. No tablet operation was performed for this source change.

# 2026-12-08 — Guarded ICB reproduced 0x101, original driver restored

Guard-only qcpep booted with IOMMU, but Adreno REV_011E still had Code 43. The guarded ICB test crashed at 40 seconds with 0x101 on CPU 1. An incomplete kernel bitmap dump retained all three QCDX rings. SecureUcodeLoad IOCTL 0x9C41241C returned 0xC0000001. The watchdog CPU's instruction was unavailable. Android ADB confirmed the guarded merged driver hash and refused read-write NTFS. Mass Storage restored original LPI SHA-256 167CA99636E9A955D2249E423009C1787026BDB756EBD1BD289EA3041A06D648. Normal Windows boot verification is pending. See gpu-wddm-from-scratch-20261206/render-only-arm64/qcpep-icb-ab/RESULT.md.

CPU EPSS profile restored from the previous signed settings through elishtsens-tc3 ThermCtl=1, with 25 sensors reported and no thermal cap. Windows still reported 1805/710/845 MHz. Requested EPSS index and actual GPU/CPU performance remain unverified. No EFI, BCD or Android partition writes during these trials.

# 2026-12-07 — Restored TSENS and battery, measured fixed CPU clocks
# Normal Windows confirmed after qcpep rollback with the baseline SHA-256. Restored signed elishtsens-tc3 as ROOT\ELISHTSENS\0000 with ThermCtl=0. Code 0, Status ok, all 25 sensors valid (0x01FFFFFF), changing temperatures. One loaded core per cluster reached 100% in samples while frequencies remained 1805/710/845 MHz. No frequency owner changed. Restored signed elishbat chg-ctl6 as ROOT\ELISHBAT\0000 and verified Started/Running. With ChgCtl=0 and qcpmictcc still Start=4, Windows sees 65% battery and four native power samples report external power, charging, and +125 mW from the attached PC cable. Wall charging and PD untested. SYSTEM backups verified on host. EFI, BCD and Android unwritten. Logs: clean-install-20261206/desktop-ssh.

# 2026-12-07 — Full ICB 0x101 rolled back, old CPU performance fault family confirmed
# The signed merged qcpep test hit 0x101 after 42.671 s (CPU 4). Merged was reverted over Windows-native NTFS and original LPI SHA-256 verified. Tablet remains in Mass Storage by user choice; normal boot still pending. Both the later 0x101 and the earlier baseline 0x109 preserve the same ARM64 data-abort PC qcpep+0xF3E8C, a near-null load in CPU boost using table base qcpep+0x1CD310. Historic 0x7E at +0xF3B18 used the same table via the separate gated PPM path. No matching evidence for this boot's historical SECVID/ZAP hang mechanism. Details in gpu-wddm-from-scratch-20261206/render-only-arm64/qcpep-icb-ab/RESULT.md.

# 2026-12-07 — Installed archived signed merged qcpep for a full ICB trial
# The signed merged qcpep SHA-256 1EFB8E22BA9C9F6E360868A6662062668B8663D987B012645B0D843A27E48A13 exactly adds 12 archived ICB edits on top of current LPI. Historic merged run reached working ICB. Fresh live SYSTEM and qcpep backups were copied and hash-checked. File installed via SSH and readback matched. Restart sent, temporary E95616D9 launched. No SSH or USB after the trial probe. Confirm screen and use qcpep-icb-ab/full-icb-backup with adb-rollback-full-icb.sh if it fails. Adreno and D3D11 unverified. EFI binaries, BCD and Android partitions unwritten.

# 2026-12-07 — Captured exact GMU failure in a one-shot QCDX ETW trial
# QCDX ETW tag E1A1000F proves p2j takes +0x2BCD98 with [x20+0x15DC]=0, the ICB bandwidth table readiness check. Preceding GMU helper at +0x2BCD78 succeeded on this path. Earlier L0 event 2703 shows the GFX3D -> GFX3D_CFG query returning C0000001; the current qcpep failure mechanism still needs confirmation. Original QCDX restored and SHA-256 verified through SSH, test task removed, REV_011E remains Code 43. The pre-test BSOD 0x109 (P4=0x18) was recovered read-only; matching symbols show qcpep8250+0xF3E8C in its exception stack and QCDX already unloaded. No EFI, BCD or Android partition writes. Evidence: gpu-wddm-from-scratch-20261206/render-only-arm64/qcdx-kd-rev011e/RESULT.md.

# 2026-12-07 — Built minimal qcpep-lpi ICB comparison image
# Exact installed signed LPI image matched the unsigned LPI body. Nine archived ICB name edits yield 11 .rdata bytes plus PE checksum, independently verified by ImageHlp and exact offset comparison. Candidate unsigned SHA-256 5FBF9697E913080DD54DE7B50AAC19E4B72FC29AC1600A207429B78005741EDC. Signed original remains available and hash-matched. Signed candidate 12675DF11D333D90C6A5CA54A48C1D5236473C8E7D339B6C0EFD6076E1899E75 installed with a verified driver backup and SYSTEM saved. Fastboot launched REV_011E UEFI. The trial stayed on the UEFI spinner. The original signed LPI driver was restored via rooted ADB by mounting only the Windows NTFS volume. SHA-256 167CA99636E9A955D2249E423009C1787026BDB756EBD1BD289EA3041A06D648 confirmed after a read-only remount. Normal temporary REV_011E UEFI launched for recovery verification. Windows verified by SSH at 192.0.2.1 after the initial probe. Live driver hash matched; qcpep and qcsmmu running. REV_011E present with Code 43 and QCDX stopped. DXGI only listed Microsoft Basic Render Driver. Initial candidate boot outcome remains unverified beyond the reported spinning UEFI screen. EFI, BCD and Android partitions were untouched. See gpu-wddm-from-scratch-20261206/render-only-arm64/qcpep-icb-ab/RESULT.md.

# 2026-12-07 — Captured QCDX pre-cleanup ring on REV_011E
# BCD export verified, E95616D9 used for both boots, one Debug loader consumed. A repeat restart of GPU0 in the same debug session yielded a 10240-byte ring captured at QCDX+2947AC before cleanup (C0000001). Timeline: 2703 callback failed, E91 confirms GMU init false, 3299/86D propagate. No 497 or 77C/783 in retained L0; earliest callback does not yet prove the specific GMU sub-branch. Removed Debug entry, verified normal boot 17:15:33, KD disabled, GPU0 REV_011E Code 43, QCDX hash unchanged. SSH now 192.0.2.1. EFI binaries/Android/driver files unwritten. See gpu-wddm-from-scratch-20261206/render-only-arm64/qcdx-kd-rev011e/RESULT.md.

# 2026-12-07 — One-shot KD complete, normal BCD restored
# Verified BCD export locally, created one temporary Debug loader, connected KD over USB EEM. B635AACA temporary UEFI exposed GPU0 REV_0D1E and BasicDisplay instead of REV_011E/QCDX, so no pre-cleanup QCDX ring was collected. Returned via the verified E95616D9 temporary UEFI, fresh Windows at 17:01:00 UTC+04, SSH now 192.0.2.1. Deleted the temporary entry, verified no BootSequence and unchanged default/display order, kernel debugger disabled, REV_011E still Code 43. One authorized debug boot consumed. EFI binaries, Android and driver files unchanged. See gpu-wddm-from-scratch-20261206/render-only-arm64/qcdx-kd-20261207-165011/RESULT.md.

# 2026-12-07 — Current 26H2 has no debug loader
# SSH on QCA639x Wi-Fi works. Current Windows reports kernel debugging disabled, debugger absent, QCDX stopped. Read-only BCD enumeration confirms a single installed OS loader and no existing Debug loader. The verified historical KD workflow used a separate loader and one-time selection; temporary UEFI alone does not enable KD. A temporary BCD edit is outside the current authorization. No tablet settings changed. See gpu-wddm-from-scratch-20261206/render-only-arm64/RESULT.md.

# 2026-12-07 — QCDX 112 ms startup failure is shorter than the archived HFI timeout
# The exact installed p2j image uses a 1 s KeWaitForSingleObject timeout for log 0x497. Expiration cannot fit the 112.38 ms StartDevice interval in the same-thread ETL. Its 100 ms FW_INIT_RESULT polling branch is compatible, but lacks observed 0x77C/0x783 or the read value. The p2j host ring pointer still resides at RVA 0x1C6B80. Next live observation requires explicit permission for a bounded debugger capture of the existing software ring before cleanup, with no arbitrary MMIO or deployment. See gpu-wddm-from-scratch-20261206/render-only-arm64/RESULT.md.

# 2026-12-07 — Narrowed QCDX Code 43 to the StartDevice return
# Current boot PnP 411 shows outer STATUS_INTERNAL_ERROR. Existing restart ETL on the same boot shows AddDevice success and matching StartDevice events 138/139, returning C0000001 after 112.38 ms. QCDX p2j was hash-matched via SSH. Events 2422/2423 bracket an internal routine and repeat the same adapter argument; PEP frequency/bandwidth fields are zero but do not prove a rail or clock failure. No same-boot live dump and no direct HFI/SMMU root cause in these traces. No writes on tablet. See gpu-wddm-from-scratch-20261206/render-only-arm64/RESULT.md.

# 2026-12-07 — GMU mapping lifetime through CM3 handoff
# Preparing ICACHE, dummy, HFI and log now publishes the boot views only after provider synchronization. Layout and failure cleanup pass mock tests, including reverse-order release and retry of retained owners. ARM64 WDK package passed. Archived QCDX evidence distinguishes GmuInternal from GmuCached and traces allocation and teardown; the actual domain acquisition/operations and CX/RPMh vote for the new miniport still need validation. No tablet writes. See gpu-wddm-from-scratch-20261206/render-only-arm64/RESULT.md.

# 2026-12-07 — A650 SQE staging and Qualcomm driver version verification
# Pinned upstream SQE from linux-firmware 20260221 is packaged and checked in DriverStore. The SQE staging callback strips the header DWORD, copies and pads coherent memory, and sets the CP instruction base with CP quiesced. ARM64 WDK and x64 tests passed. EL has Code 43 for GPU0 with both QCOM2509 devices and QCOM2519 healthy. Live SHA-256 matches archived qcsmmu HUPCF and qcpep LPI. The OEM SMMU interface identified in earlier work still needs verified GMU create/map/unmap and power lifetime before use by the new KMD. No tablet driver deployment or EFI/BCD/Android writes. Details in gpu-wddm-from-scratch-20261206/render-only-arm64/RESULT.md.

# 2026-12-07 — A650 HFI queue transport and hardware acceptance chain
# CM3 handoff now initializes the HFI v2 queue table in coherent mapped memory. ARM64 and mock tests passed for command padding/wrap, rejected full queues with no doorbell, and bounded response reads. Native power and GMU SMMU ownership are still the first blockers; HFI platform messages, SQE/ZAP, CP hardware fence, WDDM completion and D3D11 UMD follow. SSH reconfirmed GPU0 Code 43 with qcpep and qcsmmu running. The prototype was not deployed. Detailed chain in gpu-wddm-from-scratch-20261206/render-only-arm64/RESULT.md.

# 2026-12-07 — A650 GMU CM3 handoff and line interrupt preflight
# ARM64 CM3 handoff validates ICACHE/HFI/log address layout, holds reset during upload and after a failed upload, then programs HFI/log and releases reset. The preflight requires a usable line IRQ, and the WDDM ISR dispatches using RBBM status. WDK and mock tests passed. EL has qcpep and qcsmmu running, GPU0 remains Code 43 and the ARM64 triangle test over SSH sees only Basic Render. Remaining blocker is a verified Windows CX/RPMh provider and GMU SMMU-domain mapping for this KMD. No package install, no EFI/BCD/Android writes. See gpu-wddm-from-scratch-20261206/render-only-arm64/RESULT.md.

# 2026-12-07 — A650 DriverStore firmware and GMU upload callback
# The unsigned synthetic render package includes the hash-pinned upstream A650 GMU image. Native preflight reads it from DriverStore and validates its structure. The supplied Windows upload callback writes TCM and ICACHE with all payload bounds checked before the first write. The hardware start path still needs native power/reset, verified GMU SMMU mappings and assigned CP IRQ. D3D11 also needs a UMD. Live read-only SSH found Code 43 for the existing Qualcomm adapter and D3D11 feature level 11.0 only on Basic Render. No prototype deployment or EFI/BCD/Android writes. See gpu-wddm-from-scratch-20261206/render-only-arm64/RESULT.md.

# 2026-12-07 — A650 GMU firmware validated before power-on
# Added a bounded parser and integrated it into a650_engine_open before POWERED. A hash-pinned real Elish GMU firmware fixture parsed as 7 payloads and 9 reservations. Tests confirmed malformed input stops before any provider start; the normal mock handshakes and failure rollback still pass. ARM64 WDK package built. Native firmware acquisition from DriverStore, actual GMU upload/power/IRQ, and a D3D11 UMD remain pending. No firmware bundled or tablet access. See gpu-wddm-from-scratch-20261206/render-only-arm64/RESULT.md.

# 2026-12-07 — Render-only Windows GPU/GMU mapping callbacks
# Read-only SSH GPU0 REV_011E resource inventory confirms candidate ranges 0x03D00000/0x40000 and 0x03D60000/0x3F000, with raw GSI 0x14C. BootConfig is not proof of the allocated translated IRQ. Added Dxgkrnl mapping preflight and paired uncached mapping/unmapping in src/a650_windows_io.c, with cleanup ownership retained on failure. x64 mocks and ARM64 WDK package build passed. Native ElishAcquireA650Port still returns STATUS_NOT_SUPPORTED pending platform power/firmware and IRQ integration; no D3D11 UMD or target install. Read-only tablet access only; no EFI/BCD/Android writes. Results in gpu-wddm-from-scratch-20261206/render-only-arm64/RESULT.md.

# 2026-12-07 — New Adreno driver deployment preflight
# Saved a fresh online SYSTEM hive with reg save on EL and transferred it over authenticated SSH. SHA-256 and offline parsing verified ControlSet001, GPU0 REV_011E/QCDX binding and the four saved package hashes against the local archive. Backup: clean-install-20261206/gpu-ssh/elish-adreno-rollback-20261207-154247176. No driver change: display-only v0.5 is unsigned, matches REV_0D1E and cannot exercise D3D11. Render-only v0.5 is unsigned, binds synthetic ROOT and its native A650 acquisition returns STATUS_NOT_SUPPORTED; a D3D11 UMD is not present. Existing bindings, EFI, BCD and Android unwritten.

# 2026-12-07 — MMU0 fixed and GPU0 returns, QCDX fails post-start
# Live MMU0 DEV_2509\0 Code 10 / E046020D used old MAP FF-08-00-04-20, same qcsmmu SHA256 9324E50E…8674AD as Dec 4 working boot. Restored archived FF-08-20-04-02 only for MMU0, backed up the key and restarted that exact device. Both MMUs started and GPU0 REV_011E enumerated immediately as BasicDisplay. Restored verified GFXSUC E4 (0x86820000/0x1000/0x1000) and identical-hash 8280 ZAP firmware, then confirmed MMUs and GPU0 survive Windows reboot. Bound verified p2j oem7.inf to GPU0 via NewDev exact hardware ID without security-policy edits. QCDX briefly started, then Code 43 CM_PROB_FAILED_POST_START, Kernel-PnP 411 status C00000E5. DXGI list only Basic Render, hardware triangle skipped. One traced restart reproduced Code 43; saved ETL includes DxgKrnl and PEP, no decoded QCDX startup error. Current SSH 192.0.2.1; backups and logs in clean-install-20261206/gpu-ssh. EFI, BCD and Android unwritten.

# 2026-12-07 — Verified qcpep-LPI installed, Adreno still absent on first boot
# User authorized exact historical LPI binary and EPM=0. USB Mass Storage Windows partition 36 only; verified SYSTEM with logs and original qcpep backups are in clean-install-20261206/gpu-ssh/qcpep-Enable-20261207-151615535/backup. Offline readback Start=0, EPM=0, driver SHA256 167CA99636E9A955D2249E423009C1787026BDB756EBD1BD289EA3041A06D648. First boot Windows 26300 and authenticated SSH on 192.0.2.1; qcpep and qcsmmu Running, QCOM253A absent. Live EPM read 1, set back to 0 over SSH. First boot CI 3077 logged one Winload rejection for qcpep despite later Running service inventory. Second boot authenticated on 192.0.2.1 at 15:25 Dubai, with Start=0, EPM=0, the expected driver hash, qcpep and qcsmmu Running, and PEP0 status 0. QCOM253A and QCOM2509 absent; DXGI still only listed Basic Render Driver; D3D11 hardware test skipped. No BSOD reported in either LPI boot. Rollback command remains set-qcpep-offline.ps1 -Mode Rollback -RollbackControlSet ControlSet001 -UseVerifiedDriver -DriverRollbackDirectory with the backup path above. EFI/BCD/Android not written. Second boot evidence: clean-install-20261206/gpu-ssh/verified-qcpep-second-boot.txt.

# 2026-12-07 — Re-enable qcpep on Windows 26300 reproduced 0x7E
# Partition 36 alone was mounted through Qualcomm USB Mass Storage. SYSTEM and both logs were copied, hash-checked and a scratch hive loaded. ControlSet001 qcpep Start 4→0 for one boot. User reported 0x7E. Restored Start=4 in Mass Storage and independently reread it from SYSTEM with python-registry. Windows build 26300 and authenticated SSH recovered on 192.0.2.1 with the original host key. PnP still lacks QCOM253A and QCOM2509; DXGI lists Microsoft Basic Render Driver only. Pre-test hive reports EnableProcessorManagement=1; archived tests associate that value with qcpep 0x7E, current dump not analyzed. Freed about 1.5 GiB by archiving the prior MEMORY.DMP to host and removing a temporary file; 18.6 GiB free after recovery boot. EFI, BCD and Android unwritten. Evidence: work/tasks/clean-install-20261206/gpu-ssh.

# 2026-12-07 12:44 Dubai — Vulkan triangle smoke test built for A650
# ARM64 and x64 Vulkan offscreen tests built. Explicit host run passed on RTX 5070 Ti with 1152 red and 2944 blue pixels after the API fence. Default A650 Turnip selection refused the PC with no submission. Native Windows Turnip and hardware IRQ correlation are pending, with v0.5 hardware acquisition gated in src/a650_resource.c:4. No tablet. Evidence in work/tasks/gpu-wddm-from-scratch-20261206/render-only-arm64/vulkan-triangle/RESULT.md.

# 2026-12-07 12:31 Dubai — Render-only v0.5 checks GMU offsets and logical ADL paging
# ARM64 unsigned ROOT package passed WDK. x64 WDDM mocks exercised Windows GMU offset resolution, power/SMMU/HFI failure logs and rollback, QCDX HFI replay, contiguous ADL map held through fence 71, and synthetic CP IRQ fault 72. Native port remains gated in src/a650_resource.c pending a verified power/firmware and interrupt provider. WDDM 3.0 capability negotiation is pending. Tablet untouched. Evidence in work/tasks/gpu-wddm-from-scratch-20261206/render-only-arm64/RESULT.md.

# 2026-12-07 12:18 Dubai — Render-only v0.4 validates CM3 and HFI START before SQE
# Offline comparison covers mainline Linux and saved Windows GMU/PEP resources. ARM64 driver polls version-specific CM3 and HFI queue readiness, then requires matching HFI v2 START ACK before SQE. WDK and mocks passed including QCDX unrelated ACK replay, timeout/NACK rollback and WDDM fence 71 after restart. Native Windows power/firmware and HFI port remains gated. Tablet disk untouched. See work/tasks/gpu-wddm-from-scratch-20261206/render-only-arm64/RESULT.md.

# 2026-12-07 12:07 Dubai — Offline GPU0 CP interrupt correlation
# Linux SM8250 GPU SPI 300 matches Elish ACPI/Windows request GSI 0x14C. Archived E1g IoResList is a request from a removed devnode and does not prove the assigned Windows vector. Added a paired raw/translated verifier with x64 mocks and ARM64 WDK compile, no package change or tablet disk access. Native routing needs the matching assigned pair. See work/tasks/gpu-wddm-from-scratch-20261206/render-only-arm64/RESULT.md.

# 2026-12-07 11:28 Dubai — A650 Windows resource preflight and DMA/ADL mocks
# E1g REV_011E Windows GPU0 asks 0x03D00000/0x40000 and 0x03D60000/0x3F000, corroborated by the QCDX context; a saved DSDT uses 0x02C aliases. Render-only v0.3 validates returned translated ranges, compiles Dxgkrnl DMA/ADL allocation callbacks and uses the mock ADL ring through fence 71. WDK checks passed. Synthetic ROOT native provider remains gated pending PEP/GMU, CP IRQ and WDDM DMA remapping integration. No tablet. Evidence in work/tasks/gpu-wddm-from-scratch-20261206/render-only-arm64/RESULT.md.

# 2026-12-07 11:13 Dubai — A650 v0.2 mocked GMU/SMMU startup and IRQ fence
# Render-only ARM64 builds and passes WDK. Production engine with mock port runs power/SMMU/GMU/HFI/SQE, maps pages, wraps Linux IB + CACHE_FLUSH_TS in the 32 KiB ring and delivers WDDM ISR/DPC fence 71. HFI rollback, false IRQ handling, CP fault 72 and safe teardown retry passed. Native Elish port in src/a650_resource.c still returns STATUS_NOT_SUPPORTED pending verified resources and Windows platform transport. No tablet or install. See work/tasks/gpu-wddm-from-scratch-20261206/render-only-arm64/RESULT.md.

# 2026-12-07 11:06 Dubai — A650 separate render-only ARM64 prototype passes mocked paging and submit
# Unsigned ROOT\ELISHA650RENDER package passes WDK. WDDM DDI mocks map MDLs into a software aperture, verify Linux-style type-7 indirect buffer, retire fence 41 and validate the CPU-simulated triangle. Standalone hardware-only D3D11 ARM64 triangle built. Real render-platform open remains gated pending GMU/SMMU, hardware queue and UMD. No tablet or install. See work/tasks/gpu-wddm-from-scratch-20261206/render-only-arm64/RESULT.md.

# 2026-12-07 10:57 Dubai — Separate ACPI GPU0 ARM64 package passes offline checks
# Unsigned ElishA650Gpu0 v0.5 matches exact QCDX hardware ID ACPI\VEN_QCOM&DEV_253A&SUBSYS_MTP08250&REV_0D1E. ELISH_GPU0_POST logs PDO, Dxgkrnl handle, mode/address and status. INF mocks accept the archived ID and reject other/fallback devices. Native backend DDI mocks commit 1600x2560 and verify all pixels. WDK checks passed. ROOT package retained. No install or tablet I/O. See work/tasks/gpu-wddm-from-scratch-20261206/display-only-arm64/acpi-gpu0/RESULT.md.

# 2026-12-07 10:54 Dubai — A650 fixed 1600x2560 VidPN passes through present
# E1ck records POST ownership success in QCDX for 0x9C000000, 1600x2560. Saved ACPI/PnP correlate QCDX with GPU0/QCOM253A, without a direct DeviceHandle-to-PDO dump. ARM64 v0.4 fixed-mode monitor/source/target, pinned CommitVidPn, visibility and all 4,096,000 present pixels passed on mocks. validate-all passed. Unsigned ROOT test INF and tablet untouched. Evidence in work/tasks/gpu-wddm-from-scratch-20261206/display-only-arm64/RESULT.md.

# 2026-12-07 10:42 Dubai — A650 POST framebuffer mock presents at 1600x2560
# ARM64 v0.3 opens the framebuffer via DxgkCbAcquirePostDisplayOwnership, with no fixed-address fallback. Production DDI mocks showed StartDevice=0, PresentDisplayOnly=0, every pixel verified, PnP and mapping release passed. Full offline validation passed. Synthetic ROOT INF still needs a verified Windows POST PDO and real VidPN path. Tablet untouched. Evidence in work/tasks/gpu-wddm-from-scratch-20261206/display-only-arm64/RESULT.md.

# 2026-12-07 10:34 Dubai — A650 ARM64 display-only passes mocked PnP
# Default ARM64 build uses DxgkInitializeDisplayOnlyDriver and publishes unsigned ElishA6xx v0.2 under display-only-arm64/package. validate-all passed direct KMDOD DDI mocks, ARM64 and AMD64 packages. The native A650 display provider returns STATUS_NOT_SUPPORTED before claiming the panel. Next offline step is to identify the display-controller/framebuffer handoff and supported modes. No install or tablet operations. See work/tasks/gpu-wddm-from-scratch-20261206/display-only-arm64/RESULT.md and src/a650_display.c:3.

# 2026-12-07 — VirtIO display-only works in QEMU
# Separate viogpudo AMD64 package passed InfVerif and Inf2Cat. Windows 11 LTSC x64 showed problem code 0, DN_STARTED and VioGpuDod on the sole 1AF4:1050 display endpoint. QMP captured and verified the guest's 1280x800 test pattern. The prior boot also showed Windows OOBE over VirtIO after reboot. Guest-only test signature, A650 and tablet untouched. Package, log links and screenshots are in work/tasks/gpu-wddm-from-scratch-20261206/vm-smoke/qemu/virtio-display/RESULT.md.

# 2026-12-07 — QEMU Code 43 isolated beyond DRIVERCAPS
# v0.5.1 reproduced QueryAdapterInfo(DRIVERCAPS)=0xC00000BB after StartDevice=0. v0.5.2 fixes that reply, but Dxgkrnl returns 0xC0000034 in adapter creation. Marker 0x3B7D follows DxgkAddAdapter. Matching DXGADAPTER::Initialize contains the missing-UMD diagnostic; no UMD in the AMD64 package. No clean PnP start yet. QEMU paused, tablet untouched. Evidence in work/tasks/gpu-wddm-from-scratch-20261206/vm-smoke/qemu/RESULT.md.

# 2026-12-07 — QEMU PCI fixture StartDevice returns STATUS_SUCCESS
# Diagnostic v0.4.1 verified DxgkCbGetDeviceInformation=0, then failed at the unimplemented A650 platform discovery branch. Separate AMD64 v0.5 PCI fixture read 1AF4:1050 config and found two translated memory ranges, then StartDevice=0 in KD. PnP still Code 43, so post-start adapter initialization remains open. Portable tests, ARM64 contract compile and WDK package validation passed. Logs in work/tasks/gpu-wddm-from-scratch-20261206/vm-smoke/qemu/RESULT.md.

# 2026-12-07 — QEMU PCI reaches AMD64 A6xx StartDevice
# Headless QEMU, PCI 1AF4:1050, Windows 11 LTSC x64. Guest-only test signature and PnPUtil installed v0.4 INF with unchanged v0.3 SYS. KD lines 62–65 record DriverEntry 0, AddDevice 0, StartDevice 0xC00000BB, RemoveDevice 0. PnP Code 43 after callback. VM smoke acceptance reached, no physical GPU activation. Evidence: work/tasks/gpu-wddm-from-scratch-20261206/vm-smoke/qemu/RESULT.md. Host 0x133 dump implicated nvlddmkm; headless rerun reached test completion.

# 2026-12-07 — QEMU PCI smoke paused after host interruption
# Hyper-V lab VM, disk and checkpoint removed. QEMU verifies the separate 1AF4:1050 PCI display endpoint; AMD64 variant INF passed InfVerif and Inf2Cat with unchanged SYS. First QEMU boot bugchecked in guest before the miniport. Second boot reached KD before the host stopped unexpectedly at 21:00:16 Dubai on Dec 6 (Kernel-Power 41 BugcheckCode=0). Third boot reconnected and was paused after the user reported a host freeze. No A6xx StartDevice status. See work/tasks/gpu-wddm-from-scratch-20261206/vm-smoke/qemu/RESULT.md.

# 2026-12-06 — AMD64 guest PnP rejection isolated to dxgkrnl branch 0x733
# ROOT and SWD both returned Code 31 and 0xC00000BB with v0.3. The detailed KD rerun captured the original 0x733 marker before cleanup. Build 26100's DpiAddDevice rejected the software adapter ID before calling the miniport StartDevice. Existing Hyper-V VM opened via HCS, but HdvInitializeDeviceHost returned 0x80070005 from elevated MTA. No PCI fixture was attached. Guest is running, VMConnect reopened. Details and source offsets in work/tasks/gpu-wddm-from-scratch-20261206/vm-smoke/RESULT.md.

# 2026-12-06 20:28 +04:00 — AMD64 v0.3 PnP trace armed
# Revised AMD64 guest package reached DriverEntry and AddDevice (both 0), then RemoveDevice (0). The synthetic ROOT device reported Code 31 and 0xC00000BB. The same isolated Windows x64 Hyper-V guest is running with KD tracing DpiAddDevice status, its internal branch marker, and DpiDxgkDdiStartDevice. ROOT/SWD matrix staged in C:\ElishGuestRetry\PnP-Matrix.ps1. Awaiting launch in elevated guest PowerShell. No test-package StartDevice observed. See work/tasks/gpu-wddm-from-scratch-20261206/vm-smoke/RESULT.md and kd-pnp-trace.log.

# 2026-12-06 19:48 +04:00 — AMD64 guest PnP: DriverEntry revision mismatch
# Windows 11 x64 guest installed original AMD64 package as oem0.inf; PnPUtil exit 0. SetupAPI reports Code 37 CM_PROB_FAILED_DRIVER_ENTRY, 0xC0000059 STATUS_REVISION_MISMATCH. AddDevice/StartDevice were not reached. Synthetic devnode removed; VM stopped for read-only evidence capture, disk dismounted. See work/tasks/gpu-wddm-from-scratch-20261206/vm-smoke/RESULT.md and captured-setupapi.dev.log:563.

# 2026-12-07 — USB cable bugcheck 0xA fixed provisionally by disabling qcpmictcc
# USB-to-PC caused a crash after OOBE/update progress. ADB copy of 040124-62359-01 minidump plus System event 1001 show bugcheck 0xA, NULL at DISPATCH_LEVEL in nt!KeSetEvent called by qcpmictcc8250+0x107d8 (not an observed 0xA0). User authorized only Windows fix and desktop verification. Offline SYSTEM backup SHA-256 0333397103A8E26B20FED67624D698EF66C045B34C1F86EBD5FA4DDABBA8A753 and verified qcpmictcc Start 3->4 on ControlSet001, no StartOverride. DriverStore, EFI/BCD/Android untouched. Windows letter removed. Logs and rollback hive in clean-install-20261206/usb-tcc-recovery. Await Windows desktop and controlled reconnect; USB data may remain unavailable.

# 2026-12-07 — Fresh ADB logs confirm QCA6390 enumerates and qcwlan fails at OOBE
# Read-only logs in clean-install-20261206/setup-adb-20261207-102947. QCA6390 is on PCIe (VEN_17CB&DEV_1101) with qcwlan binding; System.evtx shows repeated qcwlan 5006 for Qualcomm QCA639x/NDMP1 on new boots after firmware/config install. Prior Kernel-PnP event 411 recorded Code 10. Exact firmware stage in new boot not proven by event 5006 alone. Touch works visually; OOBE committed region and keyboards and user is blocked at network choice despite State.ini COMPLETE. Existing same-UEFI release documents a demand elishpcie power cycle for Code 10; it is not installed with a startup retry here. One temporary UEFI retry sent from Android, visual result pending. No new device writes or MassStorage.

# 2026-12-07 — Touch works in OOBE; Wi-Fi unavailable in current boot
# User confirmed touch interaction and reports no Wi-Fi adapter. Last prior Windows setup log had QCA6390 PCI VEN_17CB&DEV_1101 enumerated and qcwlan Code 10 before firmware config. Current boot is not accessible through USB ADB/fastboot and thus no fresh PCI inventory or System/kernel-PnP evidence. Read logs through Android after receiving device, correlate current PCI endpoint visibility vs driver initialization, and only then choose remediation. Automatic WiFiRetry is not installed and requires an enumerated endpoint.

# 2026-12-07 — OOBE reached; Novatek touch and Qualcomm Wi-Fi setup staged offline
# User observed language selection but touch was absent. Android dmesg confirms NT36523 fw01 (panel display 66/0x42). Installed the same-UEFI tested release 1.1 signed nvtbb.sys, SHA-256 F7A67612EF4EBF45CA0EB9F056335AFBFB909DA1EA263E9472D53A7330A2003E, with verified ROOT\NVTBB binding and Panel=1. Fresh Setup logs showed QCA6390 Code 10; its qcwlan binary and m3 file already matched the release, so added only the two missing verified firmware files and known binding parameters. Both SYSTEM backups and logs are in clean-install-20261206/touch-recovery. GPU and unverified battery/Bluetooth packages not modified. EFI/BCD/Android partitions not written. Windows volume letter removed, awaiting physical exit from MassStorage, temporary Windows boot, touch/surrounding Wi-Fi check and OOBE desktop.

# 2026-12-07 — Fresh Windows passed Specialize, normal restart before OOBE
# ADB read-only logs setup-adb-20261207-100452: Sysprep_Online_Specialize_Bcd succeeded, Callback_Specialize returned 0, State.ini IMAGE_STATE_SPECIALIZE_RESEAL_TO_OOBE, WinDeploy requested reboot before OOBE and exited 0. Normal reboot returned to Android because UEFI was temporary. Rebooted to fastboot and sent the same verified temporary UEFI for OOBE; visual confirmation and desktop completion pending. Pre-first-boot Android check confirmed BCD and boot.pnd.stl hashes unchanged by Windows-only deployment.

# 2026-12-07 — Windows-only re-deployment succeeded; first boot still pending
# Second deployment via MassStorage completed at 09:50 local. DISM applied Windows 11 Pro ARM64 WIM index 3, 26300.9457 metadata, and all 45 driver packages. Windows partition 36 GUID 623aefc2-9ee1-42d3-a1d3-14dbbdfff38c preserved. Offline SYSTEM has qcpep Start=4 and Active Memory Dump. Script did not open EFI/BCD for writing or change Android. Evidence in clean-install-20261206/redeploy-keep-efi/retry-20261207/redeploy.log. Await Windows drive removal, return through Android to check BCD SHA-256 7B8EEB7CF2CB2E6D3B6EB57E54A569624F400116F97477CB7BBF995AA1125FE6 before launch, then temporary UEFI and verify Specialize/OOBE through desktop. Earlier first deployment was interrupted by a host unexpected shutdown.

# 2026-12-06 — BCD registered as system after boot; Windows deployment already failed
# Read-only ADB post-boot BCD copy has Description KeyName=BCD00000000, System=1, TreatAsSystem=1. Original Panther setuperr/setupact are byte-identical to the failed Specialize run. Fresh Panther/UnattendGC/setuperr.log records failed generalization state 6 and 0x8030000C; offline State.ini says IMAGE_STATE_UNDEPLOYABLE. Setup does not rerun Specialize on restart. Microsoft Windows Setup States recommends reapplying an image after offline undeployable failure; retain corrected EFI and plan a fresh Windows-only deployment if user authorizes. Artifacts: setup-adb-20261206-204405 (BCD flags) and setup-adb-20261206-204442 (new logs).

# 2026-12-06 — BCD system-store candidate deployed through ADB; setup result pending
# Raw BCD and all BCD-prefixed files backed up in work/tasks/clean-install-20261206/bcd-adb-repair-20261206/before-verified with device-verified SHA256SUMS. Candidate sets Description System=1 and TreatAsSystem=1 on a local clone; Objects export and bcdedit all/verbose enumeration are unchanged. Registry reload of separate unenumerated clone verified both persistent flags. Candidate SHA-256 2FF7C16E33B679A247B0FE11F382DC0B8BE2EB0974927DE18E33DA49DB1B806E was checked after device remount; old BCD and transaction logs also stored in EFI/Microsoft/Boot/elish-bcd-rollback-20261206. FAT check reported only a next-free FSInfo hint. Temporary UEFI E3A1EA0 boot sent. Await whether Specialize passes; if it fails, compare live BCD and fresh Panther records before another write.

# 2026-12-06 — Setup specialize stops because live Windows rejects the ESP BCD as a system store
# Read-only ADB collection setup-adb-20261206-203708. Panther shows spbcd.dll Sysprep_Online_Specialize_Bcd returning 0xC0000098 / 0x3EE for HarddiskVolume35 EFI Microsoft Boot BCD; exact dialog emitted after that. Copied BCD opens via elevated bcdedit /store. Copy Description KeyName=BCD00000001, FirmwareModified=1, lacks System/TreatAsSystem while host system-store Description has both. Offline enum device=unknown is not evidence of bad descriptors with tablet disk absent. No device BCD changes. Investigate correct system-store initialization before repair, preserve Windows loader and test settings.

# 2026-12-06 — Windows passed former Wininit BSOD and reached Setup
# User reports Setup message “программе установки не удалось подготовить Windows для работы на этом ПК” while “Подготовка” still spins. No USB transport in this phase. Wait for visible outcome before reboot. If setup stops, read Panther setuperr.log/setupact.log and unattendGC through Android ADB read-only. Do not infer cause from the dialog.

# 2026-12-06 — ESP FAT32 repaired, Windows boot verification pending
# User authorized ESP repair only. Raw 1 GiB sda35 backup esp-sda35-before-fat-repair.img verified against device SHA-256 50AE9927A25C67DC41A7BF1DF6933F4075E794863DD4343D02EA857C352E8F21. Android fsck_msdos repaired six invalid entries and orphan chains; the six files were copied from the installed Windows Boot/EFI and hash-verified. Final fsck_msdos -n clean. boot.pnd.stl SHA-256 9881b4e8e3401bc0ced2dfa5bcf2858ade7669da3cd200e28e208bb97c889733 after remount. Rebooted via Android ADB to fastboot and sent temporary UEFI E3A1EA06999B7D56E35F63CF3601C49D9C717968. Await display result; if 0x3B returns, acquire fresh active dump via ADB. Logs in work/tasks/clean-install-20261206.

# 2026-12-06 — Root cause of Wininit startup crash: corrupt ESP file mapping
# Verified Active Memory Dump active-adb-fffff90a895428d0.dmp. WerFaultSecure command targets wininit PID 832. Its shared report points to wininit EXCEPTION_POINTERS: 0xC0000006 with underlying 0xC0000102, in imagehlp checksum mapping from BootAppAntiRollBackCheckIfEnforcementIsNeeded. !vad and !fileobj map to \EFI\Microsoft\Boot\boot.pnd.stl. ADB fsck_msdos -n on ESP sda35 independently reports its invalid cluster 967, multiple other invalid entries and invalid FSInfo. Current and pre-clean backup STL hashes differ; both are 12518 bytes. No ESP write performed. Pending explicit ESP repair, starting with recoverable backup and FAT assessment before restoring boot files. Evidence: work/tasks/clean-install-20261206/active-wininit-root.log and active-wininit-path.log.

# 2026-12-06 — ARM64 WinPE USB layout ready for Active Memory Dump
# Customized Setup PE boot.wim index 2 in work/tasks/clean-install-20261206/winpe-active/USB. Build committed and layout verified: 928555637 bytes, all files fit FAT32, SHA-256 of boot.wim DD234FAF440BF4A91F5C5F07C949C30C002B4044DA06DA29356FF1EE22A407BC. PE launches elish-active.cmd automatically; it matches the tablet NTFS volume serial 56DE0FF3DE0FC9E7, backs up SYSTEM to USB, and sets CrashDumpEnabled=1 and FilterPages=1 with AutoReboot=0. No USB disk detected on host; actual PE boot and registry write pending. Tablet remains Android, ADB ELISH_SERIAL. Then capture 0x3B via read-only ADB and inspect wininit and WerFaultSecure user-mode contexts.

# 2026-12-06 — Fresh 0x3B via Android ADB, WerFaultSecure parent confirmed
# In post-wer-adb-verified.dmp, wininit.exe (0350) created WerFaultSecure.exe (03c4); WerFaultSecure handle 0164 points to wininit with access 001fffff. The PEB is paged out, so the initiating exception remains unknown. Blackbox PnP records problem 31 on QCOM251B (qcpil8250.sys); no causal link established. Evidence: work/tasks/clean-install-20261206/wer-origin-windbg.log and wer-process-handles.log. NTFS read-only unmounted. Baseline UEFI E95616D99355016AF863DA28762570F951DC5B10 sent via temporary fastboot boot; display outcome pending. No new Windows changes in this pass.

# 2026-12-06 — Clean ARM64 Windows, 0x3B captured, WER workaround staged
# The verified tablet pagefile contains 0x3B in WerFaultSecure.exe: win32kfull!InternalGetRealClientRect+0x24 reads [x21+0x28] with x21=0 during NtUserCreateWindowEx. Dump module PE identifiers match the installed files. The initiating failure remains unknown. Verified offline WER Disabled=1 as a reversible boot test; previous value absent, rollback via work/tasks/clean-install-20261206/test-wer-policy.ps1 -Rollback after remounting G:. CrashControl remains configured for kernel dumps. G: mapping removed. Next: temporary UEFI boot from fastboot and check whether Windows passes the crash. Evidence in work/tasks/clean-install-20261206/pagefile-windbg.log and wer-policy.log.

# 2026-12-06 19:19 +04:00 — Windows x64 ISO verified, Hyper-V VM running
# Windows 11 LTSC Evaluation x64 ISO собран и сверён SHA-256 67CEC5865EAA037A72DDC633A717A10A2BED50778862267223DDB9C60EF5DA68. VM Elish-A6xx-Smoke-x64 Running, DVD подключён, на первом старте VMConnect показал UEFI Boot Summary / SCSI DVD boot loader failed. Повторить загрузку с консолью и нажать клавишу на DVD prompt. Гостевая установка и PnP пока не выполнялись. Логи в work/tasks/gpu-wddm-from-scratch-20261206/vm-smoke/.

# 2026-12-06 19:12 +04:00 — Hyper-V VM создана, Windows x64 ISO загружается
# VM Elish-A6xx-Smoke-x64 (bb6c83f2-2bc3-40c9-ae8a-38285e3e5e70) Gen 2, Off, без сети. Повышенный New-SmokeVm.ps1 ждёт SHA-256 проверенный ISO Windows 11 LTSC 24H2 x64. Загрузка возобновляется через Fetch-IsoRanges.ps1, результаты в vm-smoke/fetch-resume.*.log и provision.log. Пользователь разрешил тестовую подпись, TESTSIGNING и KD только в госте. До PnP и StartDevice ещё не дошли. Сценарий и точки останова в work/tasks/gpu-wddm-from-scratch-20261206/vm-smoke/SPEC.md. Планшет вне области задачи.

# 2026-12-06 02:11 +04:00 — A6xx KMD после аудита: mock PnP и ARM64/AMD64 PASS
# Срез work/tasks/gpu-wddm-from-scratch-20261206. validate-all.ps1: PASS; интеграция A6xx подтверждена обеими картами линковки, PnP протестирован с моками. package-vm/ElishA6xxVm.inf и AMD64 SYS/CAT готовы для будущего гостевого smoke. Native Start завершается до активации; runtime в VM и на планшете не проверялся. Артефакты и SHA-256 в RESULT.md, сценарий гостевого прогона в VALIDATION.md. Следующий рубеж — зарегистрировать статус DxgkInitialize в госте и допроектировать render DDI.

# 2026-12-06 — GPU WDDM from scratch: офлайн-срез A6xx принят
# Создан изолированный `work/tasks/gpu-wddm-from-scratch-20261206`: A640/A650/A660/A690 profile + ring/fence core, ARM64 unsigned `.sys`, INF/catalog и единый validation runner. `validate-all.ps1` PASS: x64 tests, ARM64 core/WDDM compile, `/analyze`, PE/AA64 inspection, InfVerif `/w`+`/h`, Inf2Cat и ApiValidator Universal. Планшет, boot/BCD, DriverStore, подпись и живой KD не трогались. Следующий отдельный этап — generic VM lifecycle, затем только с явным разрешением physical-device bring-up. Подробности: `work/tasks/gpu-wddm-from-scratch-20261206/RESULT.md` и `VALIDATION.md`.

# 2026-12-05 23:20 +04:00 — Post-KB Windows fails before SSH; clean-install path blocked by transport
# After KB5127648, both verified temporary UEFI images (`B635...` bdfsid and `e95616d9` plain) were sent with `fastboot boot` but Windows never returned SSH. The tablet also stopped enumerating in ADB/fastboot after the plain attempt; likely Windows recovery/hang is on screen. No clean-install/partition/BCD write has occurred. User explicitly authorized clean 26H2, but a transport reset/Android or fastboot enumeration is required before constructing a temporary WinPE/installer path.

# 2026-12-05 21:50 +04:00 — KB installed, Windows did not return after temporary boot
# KB5127648 was installed and `Get-HotFix` confirmed it before reboot. Normal restart returned the tablet to Android; the verified temporary B635... UEFI image was sent again through `fastboot boot`, but after the second attempt the tablet has no SSH, ADB, or fastboot enumeration. No BCD/partition/flash change was made. Stop blind retries; next safe action is physical power/display recovery, then boot Windows once and verify build/D3D9On12.

# 2026-12-05 21:36 +04:00 — KB5127648 installed, reboot pending
# Windows Update COM download failed with `0x800703EE`; official ARM64 MSUs were downloaded from Microsoft CDN, copied to the tablet, and installed with WUSA `/quiet /norestart`. `Get-HotFix` reports KB5127648 installed. The checkpoint KB5043080 returned `0x80240017` not applicable and was not forced. Build remains 26100 until reboot; no BCD/boot change. Update tasks removed. Next safe step: explicit reboot, then verify build/D3D9On12 version and run desktop/NFSU GPU smoke test.

# 2026-12-05 20:27 +04:00 — Windows Update package path in progress
# WU search exposes only KB5127648 for ARM64 26100.9711. Direct COM download/install failed with `0x800703EE` under elevated task before download. Microsoft Catalog confirms the paired ARM64 checkpoint KB5043080 (610,638,429 bytes) and KB5127648 (4,533,656,052 bytes); official Microsoft CDN downloads are running in parallel on the PC. No tablet reboot or BCD change. After download: verify sizes/signatures, copy both to tablet, DISM `/Online /Add-Package` with `/norestart`, then reboot only after explicit confirmation.

# 2026-12-05 20:15 +04:00 — 26H2 Setup reaches finalize, blocked by existing EFI BCD
# Safe cleanup freed 4.08 GB on the tablet: old GPU staging qcdx/backup (0.83 GB), nine `C:\Program Files\r15-*` frame-ETL runs (2.56 GB), plus old diagnostic/cache/runtime artifacts (0.65 GB). Free space is now ~18.74 GB; installed games, Program Files system trees, and the current Codex runtime were preserved.
# Unsupported-platform bypass is effective: CompatData reports TPM/Secure Boot NoIssue. Setup with `/uninstall disable` reached Finalize and queued SafeOS/NewOS operations, then failed with `0x800703EE` because `SPGetCurrentOSGuid` cannot open the existing EFI BCD: `File is not system store`, `BCD Open failed`, `recovery partition will not be backed up`. No BCD, partition, boot, driver, or reboot change was made.
# One-shot Setup task and X: mapping were removed; ISO was dismounted. PC temporary SMB share/account removal needs an elevated local action (UAC denied in the non-elevated shell). Next step requires explicit permission before any BCD read/repair or alternative clean-install path.

# 2026-12-05 19:40 +04:00 — 26H2 official Setup blocker identified
# Setup ran correctly in tablet console session 1 via temporary `W:` share; ARM64 and Professional image matched, disk/language passed, but CompatData hard-blocked `TpmVersion` and `UefiSecureBoot`. `0xC1900200` is the unsupported-platform block, not a GPU failure. The one-shot scheduled task was removed; temporary media share/account remain only for a possible explicitly authorized bypass.

# 2026-12-05 19:30 +04:00 — setup servicing currently closing a canceled LCU
# ISO SHA-256 verified. Tablet can read setup media over temporary `\\192.0.2.1\Win26H2`; no ISO copied to tablet. `/compat scanonly` and `/skipfinalize` invoked through the UNC source, but Setup handed servicing to TiWorker; build remains 26100.
# Windows Update event 19:13:47 records KB5127648 (26100.9711) canceled with 0x800704C7 after the cleanup attempt hit a locked package. TiWorker/TrustedInstaller remain active; do not reboot or delete the remaining SoftwareDistribution cache until both exit. Free space is ~13.9 GiB.

# 2026-12-05 18:40 +04:00 — official ARM64 26H2 repair staged
# User authorized moving to 26H2. Microsoft ru-RU ARM64 ISO `26300.9457` is downloading to the PC in verified 32 MiB ranges; expected SHA-256 is `311879B09B0A990082BF4E47A1533BF994BC5379D9A41E4D386E5202DF2719A`.
# Tablet preflight: ARM64, system locale `ru-RU`, build `26100`, free space `16025346048` bytes. Plan is hash-check, run `setup /compat scanonly`, then in-place `/auto upgrade` only if setup accepts the existing edition; no BCD/partition/driver replacement.

# 2026-12-05 18:15 +04:00 — GPU control completed: native path still reproduces 540
# Current safe state: ordinary Windows, KD off; WPR stopped; no Speed.exe; game has no d3d9.dll/dgVoodoo.conf.
# The previous WARP `0` result was invalid as a GPU result: the game wrapper was still active with `OutputAPI=d3d11warp`.
# Correct hardware test `d3d11_fl11_0` produced `540=1` in NFSU (fences 113965/113966, 2.015 s to TDR).
# Clean native D3D9On12 then produced `540=1` at the first NFSU context submits (fences 116596/116597).
# Desktop-only control without NFSU produced `540=0`.
# Tablet versions: Windows 11 build 26100; SysWOW64 d3d9on12.dll 10.0.26100.4202; qcdx12x86um8250.dll 27.20.2140.0000.
# Host d3d9on12.dll 10.0.26100.9818 is irrelevant to the tablet. Do not replace tablet system DLLs or install unrelated drivers.
# Tablet cleanup removed the verified NFSU installer (1.544 GiB) and 51 old GPU/WPR artifacts (2.169 GiB); free space is now ~15.22 GiB.
# Microsoft catalog has ARM64 KB5043080 + KB5132061, but current Windows Update offers only Defender KB2267602 and the device is Pro on an unsupported 24H2 branch; do not install the MSUs blindly.
# Evidence: work/tasks/gpu-stabilize-followup-20261204/RESULT.md and the three ETL analyses named there.

# 2026-12-05 18:31 +04:00 — architecture-ordering completion audit
# Last safe offline regression: 53/53 task verifiers passed; `verify-patch-chain.ps1`
# remains excluded because it reads protected `work/dev/signed`. Current registry:
# 42 modules / 399 paths (415 containment references). Dependency graph has 42/42 nodes, 23 non-dependency
# contract edges, 41 caller groups, 23 module-evidence records and 47 module
# references, 0 confirmed depends-on edges, 0 dependency cycles, 0 recorded
# contract-graph cycles, and `GlobalCycleProof=NOT_CLAIMED`. WLAN caller and
# state ownership evidence is in
# `WIRELESS-CALLERS.json` and `WLAN-STATE-OWNERSHIP.json`; both are static-only.
# Caller coverage is explicit for 10 covered + 32 uncovered module records;
# `globalAbsenceClaimed=false`, and registry/graph/evidence paths are containment-checked.
# Two verifier portability defects found by the regression runner were fixed:
# SMMU hex parsing now supports Windows PowerShell 5.1, and thermal JSON is read as UTF-8.
# `verify-offline-verifier-compatibility.ps1` now statically guards the verifier catalog
# against known PowerShell 7-only constructs and non-UTF8 non-ASCII JSON manifest reads.
# Dependency disposition is explicit: 20 modules have direct edge evidence, 14
# evidence-only, 12 policy-boundary, and 0 unclassified non-policy modules.
# Recursive task-slice audit finds 0 nested JSON/PS1/MD artifacts outside the
# intentional `quarantine` boundary.
# Root operational boundary now catalogs all 19 root `.ps1/.cmd/.bat/.py/.sh`
# files as policy-gated observations/orchestration; its verifier passes while
# execution remains `not-executed` and `never-auto-run`.
#
# Open requirements: owner/lifecycle approval (`MODULE-OWNERSHIP.json`; overlay
# now rejects partial pending/approved records), WaveRT
# package decision, external UEFI export identity, and broader dependency/cycle
# evidence. The latest cross-module gap audit added bounded orchestration and
# error/retry contracts; nine product-dependent semantics remain unresolved.
# UEFI audit now records four local image hashes and the documented baseline, but
# keeps the migration gate BLOCKED because submodule/export identity and
# Mu_Basecore.diff lineage remain unproven; the gate now cross-checks status,
# SHA-1/export-manifest readiness, metadata containment and
# `canonicalClaim=false`, plus all four local image hashes. Error/retry verifier review is now
# closed offline: UTF-8, required fields and line-range checks pass in Windows
# PowerShell 5.1; runtime semantics remain unresolved. Next safe step: inspect
# another disjoint family while keeping owner/package/UEFI decisions unresolved.
# UEFI variant authority is additionally machine-recorded as `unapproved` for
# PcieInitDxe/Wi-Fi; only `external-export` and `local-shadow-evidence-only`
# are allowed states until external metadata arrives.
# Error/retry scope is representative-only and cross-checked against
# WLAN-STATE-OWNERSHIP; no retry copy is promoted to canonical.
# Dependency graph schema is now stricter: edge kind/status/evidence are checked,
# and unresolved edges cannot be counted as confirmed depends-on; source-level
# audio/IPCC/I2C review found no safe dependency promotion. Its
# `-RequireComplete` mode now also rejects partial dependency evidence; all
# unresolved graph edges require rationale, and the recorded contract graph
# has `0` cycles while `GlobalCycleProof=NOT_CLAIMED`.
# Independent review confirms WLAN→PCIe and data-xe→touch/battery remain
# orchestration edges, not confirmed runtime dependencies.
# Observability contract now records four sleep/WLAN artifact paths, six writers
# and four readers, while keeping all owners null and elishobs artifact-free.
# Ownership overlay gate now requires one record per registry module, empty
# owner/lifecycle for pending records, and both fields for approved records;
# current state remains 42/42 pending and unassigned.
# Open-decision gate now validates 26 unique sections, statuses, 67 contained
# evidence paths and non-empty evidence/questions/safe-next-steps.
# Auxiliary subsystem audit now records shared IPCC `GSIV 0x105` ownership as
# one explicit unresolved state contract; no interrupt owner is inferred.
# Thermal/EPSS ownership now enumerates four potential writers and an unresolved
# `ExitBootServices → Windows` handoff with `maxConcurrentWriters=1`; no runtime
# owner or device state is claimed.
# Exact-copy deletion review found no authorized candidate: callers, provenance
# or manual authorization are missing in every reviewed family; no move/delete
# was performed.
# Historical deletion gate now machine-requires replacement, caller-absence,
# provenance and authorization proofs; current action is `none`, and recoverable
# moves are disabled.
# License/vendor boundary is now explicitly separated into 3 non-mergeable
# groups; current inventory is 18 license-like files, 0 duplicate groups and
# 0 deletion candidates, with manual review still required.
# License boundary inventory now has a machine drift gate (`release=1`,
# `data/share/drv=17`, vendor-audio root `=0`); no license/vendor file was
# deleted or merged; exact duplicate inventory is currently `0/0`, roots and
# attribution paths are containment-checked, and manual review remains required.
# WaveRT contract gate now requires `canonicalClaim=false`, `not-executed`, a
# decision for unresolved status and complete `DspEnable/DspMask/DspLife`
# fields in both recorded profiles; package audit remains `INCOMPLETE` and
# `verify-audio-entrypoints.ps1 -RequireComplete` is an explicit blocking gate.
# The contract now carries two `unapproved` profile options and four acceptance
# conditions, without selecting a profile or changing package sources.
# Acceptance matrix currently checks 10 criteria, 12 scope layers and 62 evidence
# paths; `CompletionClaimed=false` remains intentional.
# Current blocking gates were rerun: dependency `-RequireComplete` is exit 2
# for partial coverage; WaveRT `-RequireComplete` is exit 2 for missing DSP
# profile fields; UEFI `-RequireReady` is exit 2 for missing external export
# commit/hashManifest metadata.

# 2026-12-05 15:13 +04:00 — builder hook `kd-dwm-builder-20261205f` подтвердил
# `C=ffff99856ac28d30`, `GPU VA=0x2900230000`, `length=0x162` и CPU ring-slot
# `ffffbb80e5a30c50`; затем на `alternate-2` debug target перестал отвечать.
# Прогон не считать stability-метрикой; нужен физический reset и обычный
# временный `fastboot boot`, `boot_b` не трогать.

# 2026-12-05 — USB SSH recovery and GPU baseline restored
# Через Android ADB root восстановлены NTFS MFT USA tails, рабочий SSH key path
# и настоящий sshd_config; SSH проверен как REDACTED\\user.
# Обычная Windows запущена одним временным fastboot boot; KD выключен,
# QCDX штатный, GPU_PHASE1_READBACK_OK, boot_b не трогался. Подробности:
# work/tasks/gpu-stabilize-followup-20261204/usb-ssh-repair-20261205g/RESULT.md.

# 2026-12-05 — начато архитектурное упорядочивание

- Семейство сна теперь разделено в `SLEEP-FAMILY.json` и
  `SLEEP-FAMILY-AUDIT.md`: `work/dev/aoss-stats` — единственный кандидат-
  источник `elishsleepst`; `sleep-measure`, `sleep-ready` и `sleep-verify` —
  отдельные observation/tooling boundaries; 13 sleep-related `pack1` файлов —
  legacy consumers/install helpers. Копии `elishsleepst_system.cmd` оставлены,
  но hash-gated; все device/power/registry/task/sleepstudy действия помечены
  `not-executed`. Проверка: 3 sleep-* каталога, 13 legacy callers, helper
  equivalence PASS.

- GPU family разделена в `GPU-EXPERIMENT-FAMILY.json` и
  `GPU-EXPERIMENT-FAMILY-AUDIT.md`: `elishgpu`/`elishgpu-d` — два distinct
  source candidates с разными C-файлами, qcdx `d6`/`p1`/`p2` — derived patch
  evidence, остальные GPU/ACPI/PEP ветки — device/KD evidence. Три общих
  helper-файла hash-gated, все 11 каталогов и 9 evidence branches помечены
  `not-executed`; `work/dev/signed` не читался.

- После sleep и GPU срезов полный офлайн-регресс — 30/30
  команд exit 0; `audit-audio-package.ps1` по-прежнему честно возвращает
  `Result=INCOMPLETE` при exit 0 из-за нерешённого Dsp contract.

- После текущих catalog/toolchain/release/WaveRT/UEFI/license/graph/GPU-caller/sleep-caller/audio-package/EPSS/tools/I2C/GPU-pool/WIN-staging/caller-coverage/data-xe-coverage/observability правок targeted
  offline regression прошёл 53/53 без запуска широкого patch-chain verifier, который читает
  защищённую `work/dev/signed`; отдельные retained-path, header-SHA и stale-
  caller guards прошли.

- `COMPLETION-AUDIT.md` теперь сверяет acceptance criteria из goal objective с
  evidence: 42 modules/399 paths, 54 registered verifier scripts and 150
  registered top-level JSON/PS1/MD task artifacts,
  plus `ARCHITECTURE-ACCEPTANCE.json` with 10 criteria, 12 scope layers and
  62 evidence checks.
  owner/lifecycle gaps, unresolved WaveRT,
  blocked external UEFI и отсутствие глобального dependency-cycle proof. Это
  progress audit, не заявление о завершении цели.

- Добавлен partial module-ID dependency graph:
  `DEPENDENCY-GRAPH.json` + `verify-dependency-graph.ps1` проверяют полный
  inventory из 42 nodes, но dependency evidence остаётся `PARTIAL`; также
  проверяются 50 lineage-evidence edges, 41 caller groups (включая GPU/pack2, sleep/package/observers и WLAN installer/retry),
  23 module evidence records / 47 module-evidence module references, 23 explicit cross-module contract edges, 0 unmodeled modules и 0 циклов
  среди подтверждённых `depends-on` edges. `GlobalCycleProof=NOT_CLAIMED`; path-level caller
  cross-product и protected `signed` paths в граф не протаскиваются.

- GPU caller mapping замкнут отдельным offline gate:
  `GPU-EXPERIMENT-CALLERS.json` фиксирует `pack2` как consumer обоих
  `elishgpu-a.sys`/`elishgpu-d.sys`, restore logs как historical evidence и
  отсутствие canonical public source; `verify-gpu-experiment-callers.ps1`
  требует distinct candidate hashes и `NOT-EXECUTED` boundary. Полный offline
  На момент GPU-среза regression был 35/35; после добавления sleep-среза
  полный regression составляет 36/36.

- Sleep caller mapping замкнут отдельным offline gate:
  `SLEEP-OBSERVATION-CALLERS.json` фиксирует `aoss-stats` как source candidate,
  `pack1` как package/rollback chain, runtime observers и `pack2` как log
  consumer. `verify-sleep-observation-callers.ps1` подтверждает `Sleep_*`
  contract и exact duplicate helper, но не разрешает удаление до миграции
  package producer. Полный regression после этого среза — 36/36.

- В registry добавлен ранее неохваченный `work/dev/elishpep` как отдельный
  `driver.elishpep` module: 6 paths, explicit `active-investigation` state,
  отдельный open-decision section и три safety-precondition/companion edges к
  EPSS, TSENS и qcpep. На момент этого среза registry = 38 modules/291 paths;
  deployment/runtime authority не объявлялась.

- В registry добавлен external `driver.qcglink` boundary: 3 vendor/stale-copy
  paths и runtime-interface edges от `driver.audio` и `driver.elishipcc` к
  опубликованному GLINK interface. `qcadcm` оставлен evidence-only, поскольку
  прямого consumer call в локальном исходном коде не найдено.

- Ownership/lifecycle gap переведён из неявного отсутствия полей в explicit
  machine gate: `MODULE-OWNERSHIP.json` содержит 39 path-free pending records,
  `verify-subsystem-catalog.ps1` проверяет точное соответствие registry IDs и
  оставляет `OwnersAssigned=0`/`LifecycleFields=0` до approval решения.

- Каталог подсистем теперь имеет производный offline guard:
  `verify-subsystem-catalog.ps1` проверяет 37 модулей и 285 путей, не создавая
  второй список путей. Ownership overlay остаётся pending, lifecycle не
  выводится из `authorityState`; `-RequireComplete` оставлен approval gate.

- P0 release-hygiene gap закрыт policy-gate: `RELEASE-EXCLUSIONS.json` и
  `RELEASE-EXCLUSIONS-AUDIT.md` явно фиксируют protected zones, personal-data /
  key / serial heuristics, binary-firmware exclusions и обязательный manual
  review. `verify-release-exclusions.ps1` — PASS; `release/` не изменялся.

- Выполнена первая безопасная deletion/migration партия: exact duplicate
  generated cache `work/dev/chg-ctl5/.toolchain` (1098 файлов, 76 MB) убран из
  active branch после path+SHA-256 проверки; recoverable copy лежит в
  `quarantine/chg-ctl5-toolchain`, retained cache — в `chg-ctl6`. Guard
  подтверждает реконструкцию из `data/share/winsdk` без изменения source/build.
  Обнаруженный caller `work/dev/p1u/build_p1u.py` переведён на retained
  `chg-ctl6/.toolchain`; header SHA и отсутствие stale `chg-ctl5` ссылки
  теперь проверяются offline.

- WaveRT package contract получил machine-readable unresolved manifest
  `WAVE-RT-CONTRACT.json`: code defaults и documented working profile разделены,
  package/consumer paths выводятся из registry, а `pack1` `DspLife=0` явно
  показывается как конфликт с p3c default `1`. Product decision по profile не
  принималась; `ContractStatus=INCOMPLETE` сохранён.

- Для внешнего UEFI добавлены `UEFI-MIGRATION-PREP.json` и
  `verify-uefi-migration-prep.ps1`: локальные shadows/variant paths проходят
  boundary check, но результат `BLOCKED`, поскольку external Mu-Silicium
  commit/hash-manifest отсутствует. Копирование, build, boot и signing не
  выполнялись.

- Для license/history P2 добавлены `LICENSE-BOUNDARY.json`,
  `LICENSE-BOUNDARY-AUDIT.md` и `verify-license-boundaries.ps1`: 18 license /
  notice files и две attribution-записи проверяются offline; automatic
  deletion candidates отсутствуют, manual review остаётся обязательным.

- Последний offline-срез добавил `WORK-DEV-BOUNDARY.json` и
  `verify-work-dev-boundary.ps1`: 114/114 непосредственных каталогов
  `work/dev` теперь явно покрыты. Patch-chain (36) и registry-referenced (16)
  отделены от 55 inventory-only веток; `work/dev/signed` вынесен в
  protected-excluded и не читался. Caller/owner slices для `chg-*`,
  `backlight*`, `elishnt*`, `thermal-ctl*` и remaining `wifi-*` уже имеют
  отдельные offline boundaries; следующий безопасный шаг — `elishgpu`/GPU
  experiment family, без выбора канона по имени каталога и без удаления.

- В текущем срезе inventory-only активные ветки получили адресное покрытие:
  `d3-pep`/`qcpep-lpi`, `elishpep-lab`, `nvtbb-atomic`/`nvtbb-idlepoll`,
  `smmu-hupcf` и отдельный read-only `driver.elishobs` добавлены в registry;
  теперь registry = 40 modules/311 paths, graph nodes = 40. Все варианты
  остаются active-investigation и not-executed.

- Для новых variants добавлены provenance guards: `QCPEP-LPI-AUDIT.json`,
  `SMMU-HUPCF-AUDIT.json`, `NVTBB-VARIANTS-AUDIT.json` и
  `ELISHPEP-LAB-AUDIT.json`. Они проверяют hashes/patch-diff/flags/safe
  defaults, а не только существование каталогов. В `nvtbb-idlepoll` default
  build теперь действительно включает `-DNVT_FIX_IDLEPOLL`; локальная
  unsigned-сборка прошла, но package/device/signing state не менялся.

- Семейство `elishbat` разобрано в `CHG-FAMILY.json`/`CHG-FAMILY-AUDIT.md`:
  `chg-probe*` и `chg-ctl*` разделены, 10 source nodes и семь lineage edges
  проверяются по SHA-256/отчётам, `chg-ctl6` точно совпадает с release source,
  а `pack1` — единственный подтверждённый caller в текущем срезе. Authority
  остаётся unresolved; исторические варианты не удалялись.

- `elishbl` разобран в `BACKLIGHT-FAMILY.json`/`BACKLIGHT-FAMILY-AUDIT.md`:
  `backlight2` остаётся candidate-unconsumed, `backlight3` и его companion
  source точно совпадают с release, а четыре live/deploy script явно помечены
  `not-executed`. Наблюдатели `pack1` не считаются package caller.

- Для уже hash-covered `thermal-ctl*` добавлен недостающий ownership guard:
  `THERMAL-OWNERSHIP.json` требует, чтобы `thermal-ctl3` явно проверял
  `elishepss Start=4`, а `elishpep` deployment — отключал EPSS и выставлял
  `ThermCtl=0`; оба пути помечены `not-executed`, authority остаётся unresolved.

- Семейство `elishnt`/`team-elishnt-*` разобрано в
  `ELISHNT-FAMILY.json`: 8 source nodes, 6 lineage edges, exact-copy
  `elishnt-r7` ↔ `team-elishnt-r8`, staged r6-r10 references в `pack2.ps1`.
  `team-elishnt-r10` — latest evidence, не канон; pack2 scripts не запускались.

- Для шести оставшихся `wifi-*` веток добавлен
  `WIFI-EXPERIMENT-BOUNDARY.json`: `wifi-gpio20/u1/wlaon` остаются
  registry-referenced candidates, `wifi-diag`/`wifi-pcie-diag`/`wifi-uefi` —
  evidence с device/UEFI scope; все отмечены `not-executed`.

- Последний offline-срез добавил `PLATFORM-SUBSYSTEMS.json` и
  `PLATFORM-SUBSYSTEM-AUDIT.md`: `elishepss`, `qcgpio`, legacy qcpep patcher и
  SLPI/sensors теперь имеют явные authority states; gate проверяет 41 файл,
  9 equivalence-групп и 4 separation-проверки. Все изменения read-only для
  device/signing/boot scope. Полный offline-регресс 2026-12-05 12:00 +04:00:
  30/30 команд exit 0; registry = 37 модулей/285 путей, 8 equivalence checks,
  `release/` clean, вложенный
  `data/xe/elish-windows` оставлен с прежним dirty state. Следующий безопасный
  шаг — продолжить карту callers/owners по остальным `data/xe` деревьям,
  не выбирать канон для этих четырёх веток; текущая caller-сверка записана в
  `PLATFORM-CALLERS-AUDIT.md`; `work/dev` boundary в отдельном срезе даёт
  114/114 покрытых immediate-child каталогов.

- Следующий срез разделил композитные `data/xe/elish-bt` и `data/xe/elish-wifi`:
  `WIRELESS-SUBSYSTEMS.json` проверяет 22 файла, 2 equivalence-группы и 4
  separation-проверки. `WIRELESS-CALLERS.json` фиксирует 2 статических WLAN
  installer/retry группы и связь с `elishpcie`; BT/WLAN authority всё ещё открыта; UEFI, firmware,
  package и signing/device boundaries не менялись.

- Исторические `data/xe/elish-cpuidle`, `elish-power` и `elish-touch-test`
  закреплены как evidence-only в `HISTORICAL-TREES.json`: 15 файлов, 1
  equivalence-группа и 1 separation-проверка проходят; `fix-idle.ps1` и любые
  device/package actions не выполнялись.

- `data/share` получил first-level semantic overlay: 19/19 каталогов покрыты в
  `DATA-SHARE-BOUNDARY.json` (vendor/source/package/artifact/tool). Это не
  объявляет vendor content каноном и не выполняет проверки подписи/деплоя.

- Прочитана цель Codex и обязательные правила `CLAUDE.md`/`START.md`/`docs/TASK-WORKFLOW.md`.
- Офлайн-срез: `data/share/src` — 199 файлов, `data/xe` — 6493, `work/dev` — 13214,
  `release` — 238, `tools` — 5923; корень не является Git-репозиторием, но
  `release/` и `data/xe/elish-windows/` содержат вложенные Git-деревья.
- Подтверждено сравнение: пары `elishpcie.c`, `elishbl.c`, `elishbat.c` между
  `data/share/src` и `release/drivers` различаются по SHA-256; `phytbl.h` совпадает.
  Удаление не выполнялось.
- Узкий разбор `elishpcie`: `data/share/src` и `data/xe/elish-windows/drivers`
  совпадают (базовая версия), а `work/dev/elishpcie-gpio20/src` и `release/drivers`
  совпадают между собой и содержат отдельную GPIO20-логику. Релизный каталог не
  содержит самостоятельного `build.sh`; полный разбор — `work/tasks/architecture-ordering-20261205/ELISHPCIE-AUDIT.md`.
- Добавлен черновой машинно-проверяемый реестр подсистем и ролей source/build/
  experiment/release: `work/tasks/architecture-ordering-20261205/SOURCE-REGISTRY.json`
  и `verify-source-registry.ps1`; последний прогон: `PASS`, 20 модулей, 125 путей,
  4 equivalence checks.
- Разобрано семейство `nvtbb`: общие `INF/build/fw`-файлы совпадают, но все
  основные `nvtbb.c` имеют разные хеши; `release/touch` совпадает с рабочей
  веткой `work/dev/nvtbb-disp`, а не с базовым `data/share/src/nvtbb`. Итог:
  `work/tasks/architecture-ordering-20261205/NVTBB-AUDIT.md`; удаления не было.
- Функциональная цепочка подтверждена diff и compile-time flags: база → WDT/D0 →
  display gate; подробности и граница будущей миграции —
  `work/tasks/architecture-ordering-20261205/NVTBB-FUNCTION-AUDIT.md`.
- Исполняемые входы `nvtbb` отделены от исторических ссылок: найдено 8 сборочных/
  подписывающих entrypoint'ов, все пока сохранены; классификация внесена в аудит.
- WaveRT-копии разобраны: рабочий кандидат `work/dev/d5-audio/p3c/src` отличается
  от базы локальными изменениями `dsp.h`/`plat.c`, имеет unsigned и signed evidence;
  публичный `release`-контур для elishwav отсутствует. Подробности:
  `work/tasks/architecture-ordering-20261205/WAVE-RT-AUDIT.md`.
- WaveRT package/config contract проверен по исходному `.inx`, v1 и v2 INF и
  `p3c/dsp.h`: кодовые defaults `DspEnable=0/DspMask=0xFF/DspLife=1`, но все
  текущие INF не задают эти параметры, поэтому проверенный режим `1/4/1` чистой
  установкой не воспроизводится. Добавлены `AUDIO-PACKAGE-AUDIT.md` и
  `audit-audio-package.ps1`; текущий результат `INCOMPLETE` намеренный до
  продуктового решения, пакет не менялся.
- Офлайн-hygiene релизного среза выполнен без чтения `secrets/`: PEM/private-key,
[redacted]
  `audit-release-hygiene.ps1 -FailOnFinding` и реестр проходят; бинарные файлы
  намеренно исключены. Подробности — `RELEASE-HYGIENE-AUDIT.md`.
- Для `work/dev/p1*`/`p2*` построена карта цепочки входов и выходов в
  `PATCH-CHAIN-AUDIT.md`. В p2f..p2j устранена лишняя зависимость от
  `work/releases/gpu-p2e-stable`: `SRC` переведён на бит-в-бит совпадающий
  `work/dev/p2e`; пять offline-сборок сохранили прежние SHA-256. Gate
  `verify-patch-chain.ps1` и общий реестр проходят (`PASS`, 12/74/4).
- В registry добавлен `classPolicy` версии 1 и документ
  `PATH-CLASSES.md`: `source/experiment/release/evidence/vendor/tool/backup`.
  Verifier проверяет физический prefix и допустимость роли; текущий прогон
  `PASS`, class summary: `source:26, experiment:12, release:9, evidence:27`.
- `verify-patch-chain.ps1` расширен на все nodes p1d..p1z: проверяет entrypoint,
  unsigned output, linear/merge/alternative edges и reference inputs p1x.
  Текущий прогон `PASS`, `CheckedEdges=35`; планшет, подпись и deploy не
  выполнялись.
- Для nvtbb завершена caller-сверка: `release/touch/build.py` отмечен единственным
  `canonical-public`, `work/dev/nvtbb-disp/build-nosign.sh` —
  `active-local-evidence` с caller `sign2.sh`, остальные базовые/WDT/A-B группы
  помечены historical, signing/package — consumer-not-builder. Добавлены
  `NVTBB-CALLERS-AUDIT.md`, `NVTBB-ENTRYPOINTS.json` и gate; прогон `PASS`,
  8 групп, public/local source equivalence подтверждена. Registry теперь
  `47` путей.
- Для `elishpcie` добавлены caller manifest/audit и gate: base —
  `historical-base`, `work/dev/elishpcie-gpio20` — `active-local-evidence`,
  `release/drivers/elishpcie` — `release-derived`; GPIO20/release equivalence и
  отличие от base подтверждены. `verify-elishpcie-callers.ps1` — `PASS`, 4
  группы; registry теперь `49` путей.
- Для `elishbat`/`elishbl` добавлена caller-сверка: `elishbat` имеет цепочку
  `chg-ctl6 → pack1 → service`, и release совпадает с локальным кандидатом;
  `backlight2` для `elishbl` помечен `candidate-unconsumed`, release отделён.
  `ELISH-POWER-AUDIT.md`, два манифеста и общий gate проходят офлайн; registry
  теперь `53` пути.
- Для `elishusb`/`elishlink` добавлена карта входов: current `data/share` не
  смешивается с историческими `data/xe`/pre-* и `work/dev/fixes`; `release/usb`
  `elishotg` отмечен отдельным host/OTG-контуром, а не заменой `elishusb`.
  `USB-LINK-AUDIT.md` и gate проходят (`7` групп); registry теперь `57` путей.
- Для audio добавлен `AUDIO-ENTRYPOINTS.json`: `p3c → pack1 → elishwav` и три
  package sources проверяются отдельно. Gate проходит как проверка структуры,
  но сообщает `ContractStatus=INCOMPLETE`, потому что ни один INF не задаёт
  `DspEnable/DspMask/DspLife`; registry теперь `59` путей.
- Для audio добавлен `AUDIO-PACKAGES.json`: v1/v2 package closure и отдельный
  `pkg-elishwav-dsp` artifact получили SHA-256/provenance guard. Две полные
  INF/CAT/SYS цепочки и четыре эквивалентности проверяются офлайн; canonical
  package по-прежнему не выбран, callers не заявлены, установка не выполнялась.
- UEFI `EpssPerfDxe` отделён от Windows `driver.elishepss` в модуль
  `uefi.epssperfdxe`; `.c` и `.inf` двух shadow-деревьев проходят exact hash
  gate, а ownership EPSS остаётся unresolved.
- Для `data/share/tools` добавлен `TOOLS-AUDIT.json`: `nbdsrv` и `nvtspi`
  разведены как самостоятельные неканонические инструменты; проверяются
  четыре внешних `nbdsrv` caller-а, ELF64/AArch64-заголовки и provider
  `/proc/NVTSPI`, без запуска бинарников.
- Для `data/share/i2c` добавлен `I2C-AUDIT.json`: `driver.qci2c` размечен как
  external Qualcomm package с полной INF/SYS/CAT closure, а `cs35probe.sys`
  остаётся source-to-artifact-unproven диагностическим output.
- Для `data/share/gpu` добавлен `GPU-DATA-SHARE-AUDIT.json`: 24 retained
  binaries в 12 signed/unsigned families проходят hash/size/PE inventory;
  producer, canonical и deployment authority не заявляются.
- Для смешанного `data/share/win` добавлен `WIN-STAGING-AUDIT.json`: все 102
  файла распределены ровно по 6 функциональным категориям без ложного
  объединения в один runtime module.
- Для partial dependency graph добавлен `CALLER-COVERAGE.json`: 9 caller-covered
  модулей и 33 explicit uncovered records со статусом/evidence; глобальное
  отсутствие callers намеренно не заявляется.
- Для `data/xe` добавлен `DATA-XE-COVERAGE.json`: все 23 top-level trees имеют
  явный module/boundary mapping, mixed/protected entries не получают canonical claim.
- Для ACPI/UEFI добавлена boundary-карта: release ACPI — выбранный slice,
  UEFI local shadows имеют `12` одинаковых общих файлов и `14` дополнительных
  Windows-файлов, а authority остаётся внешним WSL Mu-Silicium. Gate `PASS`;
  registry теперь `63` пути.
- В `SOURCE-REGISTRY.json` добавлены обязательные `authorityState` и
  `canonicalPath`; verifier теперь запрещает заявлять канон для unresolved,
  external и active-investigation модулей. Последний registry-прогон `PASS`;
  состояния и решение записаны в `DECISIONS.md`.
- GPU patcher registry расширен до qcdx/qcpep/dsdt/qcwlan/BT: manifest и
  master-report coverage проходят, а qcdx остаётся единственным семейством с
  отдельным 35-edge структурным gate. Registry теперь `70` путей.
- Release provenance оформлен отдельным manifest/gate: все 9 верхнеуровневых
  зон `release/` покрыты, 12 групп проверены, 4 equivalence подтверждены;
  `drivers/elishbl` явно остаётся `unresolved-provenance`. До consumer gate
  registry содержал `73` пути и `12` модулей.
- Release consumer gate проверяет 25 локальных Markdown-ссылок и находит 0
  broken links; область проверки явно ограничена навигацией, без signing или
  device validation. Registry теперь `76` путей.
- Для каждого unresolved/candidate/active/external authority добавлен явный
  вопрос и безопасный следующий шаг в `OPEN-DECISIONS.md`; gate
  `verify-open-decisions.ps1` проходит (`9` модулей), а до auxiliary-среза
  общий registry был `13/76/4`.
- В registry добавлены три ранее неохваченных same-name кластера:
  `driver.elishipcc`, `uefi.pcieinitdxe`, `driver.elishtsens`. Их audit/gate
  проверяет 40 файлов, 10 equivalence-групп и 2 separation-проверки; общий
  registry после этого среза был `16` модулей и `104` пути. Authority намеренно остаётся
  `candidate-unresolved`/`active-investigation`/`unresolved`.
- Registry coverage расширен на `cs35probe`, `TouchProbe`, `elishdod`, старые
  WaveRT-каталоги и `nvtbb-diag/garbage/wdt`. Сверка верхнего уровня
  `data/share/src` даёт `UnregisteredCount=0`; auxiliary gate теперь проверяет
  `69` файлов и `19` equivalence-групп, общий registry был `19/122/4`.
- Для смешанного `data/xe` добавлен semantic overlay: `23/23` top-level дерева
  классифицированы, `verify-data-xe-boundary.ps1` — `PASS`. Boot images,
  firmware, tools, evidence и release artifacts отделены от source authority.
- Последний полный offline-прогон 2026-12-05 11:38 +04:00: registry, decision,
  auxiliary, patch-chain, nvtbb, elishpcie, power, USB/link, ACPI/UEFI, GPU
  patchers, release provenance/consumers и hygiene — `PASS`; audio
  structure/package — ожидаемый `INCOMPLETE` из-за отсутствующих
  `DspEnable/DspMask/DspLife` в INF.
- Карта, SPEC, решения и очередь: `work/tasks/architecture-ordering-20261205/`.
- Следующий безопасный шаг: продолжить инвентаризацию оставшихся cross-root
  clusters и callers внутри `data/xe` (в первую очередь elishepss,
  elish-acpi/elish-pep, qcgpio и sensors), затем подготовить вопросы владельцу
  по WaveRT, `elishbl`, `elishpcie`, IPCC, TSENS и внешнему UEFI authority.
  Продуктовые решения пока не подменять офлайн-миграцией.
  Устройство,
  BCD/boot, подпись,
  KD и `secrets/` не затрагивались.

# elish — GPU 540: реальный DXGK SubmitCommandVirtual 2026-12-05

## Точный Dpi StartDevice-захват 2026-12-05 13:08 +04:00

## Ранний qcdx registration и page-table capture 2026-12-05 13:30 +04:00

- В `kd-qcdx-registration-20261205a` ранний debug-boot поймал DDI callback
  в `qcdxkm8250+0x3422c0` при базе `fffff801`a8800000. Статически это
  wrapper, который сохраняет DXGK-интерфейс и вызывает глобальный указатель
  по `qcdx+0x1e6fc8`; live значение указателя — `qcdx+0x2934b0`, то есть
  восстановленный `DxgkDdiStartDevice`.
- Важная поправка к прошлому чтению: на входе `DpiStart` `x0` — таблица
  callback-ов, а настоящий qcdx adapter context приходит в `x1`. Для
  `x1=ffffcd86`51bc4000` live fields дали:
  `adapter+0x4148=ffffcd86`51aac010` (GraphicsGlobalPT) и
  `adapter+0x4150=ffffcd86`51b9a010` (GraphicsPerProcessPT). Оба объекта
  содержат общий backing/root pointer `ffffcd86`524fc5e0`; page-table init
  действительно выполняется.
- Это закрывает две ложные гипотезы: qcdx не пропущен и PT init не является
  недостижимым мёртвым кодом. Следующий вопрос — не регистрация, а
  соответствие этого root конкретному DWM IB и состояние `CP_SMMU_TABLE_UPDATE`
  перед `540`.
- Rollback завершён: новая запись Windows `13:26:22 +04:00`, KD off,
  wrapper `stopped/KdAlive=false`, qcdx/SMMU hashes и все baseline DWORD
  совпали, `boot_b` не трогался. Сырые данные: `kd-qcdx-registration-20261205a`.

## Связка DWM IB → SMMU update → CP 2026-12-05 13:50 +04:00

- В `kd-dwm-ib-smmu-20261205a` обычная Windows с включённым Qualcomm GPU
  прошла `60 measured Present calls` без `540`; это контрольный healthy-window,
  а не воспроизведение сбоя.
- Свежий preempt/ring snapshot дал завершённый пакет: один
  `CP_SMMU_TABLE_UPDATE` (`encoded_root=0x1ee521000`, `context_id=0`) на
  ring index `8032`, затем первый `CP_INDIRECT_BUFFER` на index `8072` с
  `GPU VA=0x2900320000` и `975 DWORD`. Между ними явного
  `WAIT_REG_MEM/TLBSTATUS` нет.
- CP observer в том же окне поймал `CP` и fence/ring state; submit не был
  повреждён, а DWM/UMD завершил тест. Значит, текущая доказанная точка —
  корректно сформированная последовательность root-update → IB; это не
  подтверждает cache/TLB как причину `540` и пока не даёт основания менять
  драйвер или registry.
- Захват завершён, сырые данные: `kd-dwm-ib-smmu-20261205a`, ETW
  `context-control-measure-79328d9c056f42019ac991a26471133c`.

## Fault-shaped triple-run capture 2026-12-05 14:10 +04:00

- В `kd-dwm-qdi-20261205b` запущена именно серия `single → alternate →
  single`; все три пробника завершили по 60 Present на Qualcomm GPU.
- Во время `alternate-2` preempt snapshot дал
  `completed=3285, started=3286, submitted=3287`; в видимом ring tail первый
  `CP_INDIRECT_BUFFER` имеет `GPU VA=0x290012a000`, `975 DWORD`, перед ним
  присутствует явный `WAIT_REG_MEM` (`0x2a1fd`). Для следующего окна
  `completed=4846, started=4847, submitted=4848` видны
  `CP_SMMU_TABLE_UPDATE root=0x1dc502000/context=0` и первый IB
  `GPU VA=0x2906f60000`, `965 DWORD`, без явного TLB wait.
- QDI ring снят целиком в `qdi-ring.bin`; ETL без потерь сохранён. Прямой
  offline-фильтр события `540` для этого ETL ещё не завершён из-за медленного
  чтения 596-МБ WPR-файла, поэтому эти окна пока называются fault-shaped, а не
  окончательно `540`-привязанными.
- Rollback завершён: SSH в обычную Windows работает, wrapper остановлен,
  `EnableSystemCache=1`, `GraphicsFlushTlb=1`, `SmmuPtCaching=1`, qcdx/SMMU
  hashes baseline, `boot_b` не трогался. Сырые данные:
  `kd-dwm-qdi-20261205b` и `context-control-measure-db70a01be26e468981e42ef49b16fcf8`.

- В `kd-dpi-start-reload-20261205h` абсолютная точка
  `dxgkrnl!DpiDxgkDdiStartDevice` (`fffff801`7acffc28) сработала
  повторно; модуль `qcdxkm8250` был загружен по базе
  `fffff801`7ec70000, а его статические адреса `+0x2934b0`, `+0x29ba78`
  и `+0x29b168` были валидны по disassembly.
- Disassembly `DpiDxgkDdiStartDevice` показал фактический indirect callback:
  `[x0+0x98]`. В пойманном вызове это `BasicRender!DlpStartDevice`
  (`fffff801`7d81e110), не `qcdxkm8250+0x2934b0`; поэтому PT-hook-и
  qcdx не сработали. Это доказывает BasicRender-вызов для данного адаптера,
  но не доказывает отсутствие более раннего qcdx StartDevice: после обычной
  загрузки `QCDX` сейчас `Running`, а Qualcomm PnP-устройство `OK`.
- Все точки `50–53` сняты, запуск продолжен, затем выполнен временный
  `fastboot boot`. После новой загрузки проверено: `KERNEL_DEBUGGER_ENABLED=False`
  и `KERNEL_DEBUGGER_NOT_PRESENT=True`; `EnableSystemCache=1`,
  `GraphicsFlushTlb=1`, `SmmuPtCaching=1`, хеши qcdx/SMMU совпали с baseline.
  KD-wrapper остановлен в состоянии `stopped`, `KdAlive=false`.
- Следующий шаг — не менять cache/TLB и не удерживать DWM: сделать ранний
  boot-time захват регистрации qcdx и всех callback-ов `DpiStart` до обычной
  загрузки, затем повторить first-IB только после подтверждения, что qcdx
  реально зарегистрировал DDI. Read-only post-boot проверка уже показала:
  `QCDX/qcsmmu Running`, Qualcomm PnP `OK`, драйвер `oem23.inf`.

## Продолжение: descriptor и владелец page-table 2026-12-05 12:18 +04:00

- Свежий ordinary-Windows/KD-прогон `kd-ib-map-builder-20261205c` подтвердил
  на `qcdxkm8250+0x1dd60` точный IB GPU VA `0x2900230000`; в этом окне длина
  была `0x162` DWORD (354 DWORD), а ring перед записью содержал старый слот.
  Тот же VA пришёл повторно с другой длиной (`0xa`), поэтому тело IB всё ещё
  нельзя читать как CPU-адрес.
- Hook `qcdxkm8250+0x3a7d0` не дал match по ожидаемому VA; поле `+0x78c0`
  engine-контекста также не содержит валидного SMMU snapshot. Статический путь
  уточнён: `FUN_14029b168` создаёт `GraphicsGlobalPT` в adapter `+0x4148` и
  `GraphicsPerProcessPT` в `+0x4150`, а не в submit-context.
- Отдельный ранний hook в `kd-pt-create-20261205d` поставился до загрузки
  `qcdxkm8250`, затем был разрешён после `.reload`, но инициализация page-table
  уже прошла. Это не результат захвата; следующий узкий вариант — `sxe
  ld:qcdxkm8250`, затем breakpoint `+0x29b168` на той же загрузке.
- Прогон диагностический, stability-метрикой не считать. Rollback завершён:
  обычная Windows, KD off, `EnableSystemCache=1`, `GraphicsFlushTlb=1`,
  `SmmuPtCaching=1`, хеши `p2j/qcsmmu` совпали, `boot_b` не трогался.
- Последний заход `kd-qcdx-load-20261205e` добавлял `sxe ld:qcdxkm8250.sys`,
  затем абсолютные точки на `+0x29b168/+0x174f0`; `FUN_14029b168` в этом boot
  уже не вызвалась. Это закрывает прямой runtime-hook этого init-пути: нужен
  отдельный ранний захват загрузчика/StartDevice, а не дальнейшее удержание DWM.
- Проверен и module-qualified deferred-вариант `qcdxkm8250.sys+RVA` в
  `kd-pt-deferred-sys-20261205f`: WinDbg всё равно оставил точки pending и
  `ELISH-PT-CREATE/ACTIVATE` не появились. Live-hooking этого init-пути больше
  не расширять; следующий срез только offline — восстановить callback
  `StartDevice` из заполнения DDI-таблицы и подготовить один адресный hook на
  уже вычисленный абсолютный entry до загрузки устройства.
- Offline-карта завершена: `local_5e0 = FUN_1402934b0` — реальный
  `DxgkDdiStartDevice`, `local_320 = FUN_14029fcb0` — индекс 90,
  `DxgkDdiSubmitCommandVirtual`; внутри StartDevice вызывается
  `FUN_14029ba78`, где создаются page-table. Артефакт:
  `work/tasks/gpu-stabilize-followup-20261204/DXGK-TABLE.md`.

## Продолжение: внутренний callback и откат 2026-12-05

- Live-перехват подтвердил callback `qcdxkm8250+0x2ad0f0`; его аргументы дают
  context `x0`, fence `x1`, DWORD count `x3`, GPU VA IB `x4` и private-data
  pointer `x7`. Из `context+0x8` поле `+0x1220` разрешается в следующий
  сборщик `qcdxkm8250+0x1bfe0` (`FUN_14001bfe0`).
- `FUN_14001bfe0` передаёт GPU VA и длину в `FUN_14001dd60` (`+0x1dd60`),
  которая формирует ring-команду `CP_INDIRECT_BUFFER`; это точная граница
  перед записью descriptor, но сама команда остаётся в GPU VA/SMMU-буфере.
  Полные 975 DWORD в этом прогоне не снимались.
- Прогон `kd-vsubmit-callback-20261205b` был остановлен breakpoint-ом и не
  используется как метрика стабильности. KD-wrapper остановлен в
  `no_debuggee`; обычная Windows подтверждена новым boot `11:36:43 +04:00`,
  KD off, `EnableSystemCache=1`, `FlushTLBOnEverySubmit=1`, исходные хеши
  `p2j/qcsmmu` совпали, `boot_b` не трогался. Фикс драйвера не применялся.
- Следующий безопасный шаг — офлайн разобрать SMMU GPU-VA→RAM mapping либо
  подготовить один узкий hook на `+0x1dd60`/владельца allocation; cache/TLB
  патчи до этого не применять.

- Офлайн-карта DXGK подтверждена live: `qcdxkm8250+0x29fcb0` — фактический
  `DXGKDDI_SUBMITCOMMANDVIRTUAL` текущего `p2j`, база модуля в этом запуске
  `fffff803`84360000. Перехват сработал на обычном D3D9On12/DWM-прогоне.
- Первый видимый submit: GPU VA `0x00000029`00180000, размер IB `0x1d8`,
  private data `0xac` байт с заголовком `ccaabbee`, fence `0x2012`,
  engine/node `0/0`. Далее видны fence `0x2013..0x2015`; ETW `540` пришёл
  в `11:10:44.416792 +04:00` на completed `8215`, а следующий fence `8216`
  оказался до границы захвата. Это первая подтверждённая связка DWM submit → 540.
- Первый прогон был чистым по трассе: `540=1`, `175=6150`, `177=6150`,
  `events_lost=0`, 1200 Present. Второй breakpoint-прогон дал нужные аргументы,
  но был намеренно остановлен из-за удержания KD и не используется как показатель
  производительности.
- Все точки очищены, KD/BCD откат выполнен: `KERNEL_DEBUGGER_ENABLED=False`,
  `KERNEL_DEBUGGER_NOT_PRESENT=True`, загрузка `11:13:01 +04:00`; `boot_b` не
  трогался. Артефакты: `work/tasks/gpu-stabilize-followup-20261204/kd-vsubmit-real-20261205a/`
  и `context-control-measure-cc31c428d05f489ab87dac601a8062ff/`.

# elish — GPU 540: контрольный debug-захват 2026-12-05

- Свежий короткий прогон обычной Windows с KD воспроизвёл `540=1` при `175=6017`,
  `177=6017`, `events_lost=0`; probe выполнил `1200 Present`. ETL:
  `work/tasks/gpu-stabilize-followup-20261204/context-control-measure-76c2cf4481e9473e843bf62ac7ae2713/gpu.etl`.
- Три внутренние точки engine-table (`qcdx+0x3c350`, `0x3ca00`, `0x3fbe0`)
  и вероятный top-level `qcdx+0x150e0` за этот прогон не сработали. Следствие:
  статическое имя `VedSubmitCommandsVirtual` по `0x3ca00` не доказывает, что
  именно эта функция является исполняемым DXGK dispatch для текущего D3D9On12
  маршрута. Следующий разбор должен восстановить фактический `DXGKDDI_INTERFACE`
  из `StartDevice`, а не добавлять новые догадки по engine-table.
- Во время повтора запись ETL сначала не стартовала из-за нехватки места на
  планшете (свободно ~222 МБ); удалён только старый неиспользуемый temp-файл
  `C:\Users\user\AppData\Local\Temp\wct866D.tmp` размером 145027984 байт.
- Rollback завершён: `KERNEL_DEBUGGER_ENABLED=False`, wrapper остановлен,
  `EnableSystemCache=1`, `FlushTLBOnEverySubmit=1`, `boot_b` не трогался.
- Фикс драйвера не применялся. Для следующего захвата нужен только offline/live
  mapping фактического DXGK submit callback и затем один breakpoint с аргументами
  `DXGKARG_SUBMITCOMMANDVIRTUAL` плюс SMMU `FSR/FAR/CB`.

# elish — APK и стабильность GPU

## 05.12.2026 — найден правильный DDI для следующего захвата; p2k не является фиксом

- Read-only Android baseline после ручного перехода: `ro.product.device=elish`, Android `15`, слот `_a`, kernel `4.19.157-canary-20250908-a16-gc68205e9c`, GLES `Qualcomm Adreno 650`, `SurfaceFlinger GPU missed frame count=94`. Это подтверждает, что Android-путь GPU жив, но не заменяет Windows/SMMU-снимок.
- В декомпиляции загруженного `qcdxkm8250` функция `VedSubmitCommandsVirtual` находится по RVA `0x3ca00` (`FUN_14003ca00`) и при инициализации таблицы DDI записывается в `param_3[3]` (`data/xe/elish-gpu/work/qcdxkm8250.c:42102`, `:292352`, `:292367`). Это правильная точка для D3D9On12 virtual-submit; прежний `qcdx+0x2da104` относится к `RenderKm` и для этого маршрута не вызывается.
- Внутри `0x3ca00` сохраняются аргументы virtual-команды и private-data pointer; следующий узкий KD должен снять `x0..x7`, `param_8` и первые поля private data для DWM DMA длиной `0x3cf` DWORD, затем сопоставить их с QDI `C`, `H`, fence и SMMU fault/status до `ResetEngine`.
- Рабочая гипотеза: сбой на границе SMMU/TLB/видимости fence. До проблемного IB уже встречаются `CP_SMMU_TABLE_UPDATE` либо `TLBIALL → TLBSYNC → WAIT_REG_MEM(TLBSTATUS)`, а после вытеснения `RPTR/WPTR` дошли до конца, но fence остаётся старым. Это ещё гипотеза, не доказательство.
- `HUPCF=1` уже был активен в одном проверенном живом запуске qcsmmu; отдельный `p2k-renderkm` меняет только два `MmCached` аргумента внутри `RenderKm`, причём ветка часто обходит этот вызов. Не деплоить ни p2k, ни новый cache-патч до live-снимка `FSR/FAR/CB`.
- Безопасный следующий шаг: read-only база Android/обычной Windows, затем один короткий debug boot с breakpoint только на `qcdx+0x3ca00` и SMMU fault snapshot. `boot_b` не трогать; после прогона вернуть обычную Windows и проверить KD off, прежние хеши драйверов, `EnableSystemCache=1`, `FlushTLBOnEverySubmit=1`.

## 05.12.2026 03:50 +04:00 — записан первый IB descriptor; тело GPU-буфера CPU не видит

- Отдельный debug boot `dwm-ib-bytes-20261205f` проверил канал записи на виртуальном submit. GPU VA первого IB `0x2900230000` в адресном пространстве DWM не переводится CPU page tables (`Arm64VtoP ... zero PDPE`, `0xD0000147`), поэтому чтение `dq 0x2900230000` ожидаемо даёт `????????`; это GPU VA, не CPU VA.
- Из уже подтверждённого кольца записан настоящий бинарный `CP_INDIRECT_BUFFER` descriptor: `70bf8003 00230000 00000029 000003cf` — GPU VA `0x2900230000`, `975 DWORD`. Артефакт: `kd-dwm-save-20261205d/first-ib-descriptor.bin` (16 байт). Полное тело этих 975 DWORD пока не записано; для него нужен SMMU GPU-VA→RAM walk или перехват до virtual submit, не SAVE-record.
- Попытка hook на `qcdx+0x2da104` не сработала: это ветка RenderKm, а данный D3D9On12 путь использует `DXGKARG_SUBMITCOMMANDVIRTUAL`. Новый extractor `extract_dma_capture.py` оставлен как заготовка, но `dma3900.bin` не считать полученным.
- Возврат завершён: `KERNEL_DEBUGGER_ENABLED=False`, BootRecord `91775`, `FlushTLBOnEverySubmit=1`, `EnableSystemCache=1`, KD-wrapper остановлен. `boot_b` не трогался.

## 05.12.2026 03:28 +04:00 — первый DWM IB пойман, обычная Windows восстановлена

- Длинный `Steady`-прогон `dwm-save-20261205d` поймал связку первого DWM IB до вытеснения: `completed=7655`, `started=7656`, `submitted=7657`; context CPU VA `0xffff820f68c63aa0`, QDI sequence `72661`, GPU save record `0x80004da000`, первый IB GPU VA `0x2900230000`, размер `975 DWORD = 3900 Б`. QDI ring сохранён: `kd-dwm-save-20261205d/qdi-ring.bin`; привязка: `kd-dwm-save-20261205d/first-ib-binding.json`.
- SAVE до и после CP-хита отработал одинаково (`0xb88` байт каждый), но CPU alias `0xffffd8f848000000` для IB недоступен KD (`????????`), поэтому сами PM4-байты первого IB не получены. Получена точная идентичность/граница IB и контекст, а не содержимое команд. Снимки: `kd-dwm-save-20261205d/ib1-save-before.bin`, `kd-dwm-save-20261205d/ib1-save-after.bin`.
- ETL длинной серии целый: `events_lost=0`, `DxgKrnl 175=5099`, `177=5099`, `540=2`. В этой серии целенаправленно удерживался kernel break для SAVE, поэтому `single60-1` завершился по timeout; это не чистый контроль стабильности.
- Rollback завершён: `KERNEL_DEBUGGER_ENABLED=False`, BootRecord `91496`, `FlushTLBOnEverySubmit=1`, `EnableSystemCache=1`, QDI `STATE=KeyAbsent`; run-specific KD wrapper остановлен. `boot_b` не трогался.

## 05.12.2026 — rollback после неудачного debug boot завершён

- Планшет вернулся в обычную Windows, новый System boot record `90931`. Подтверждены штатные p2j/qcsmmu, `EnableSystemCache=1`, `FlushTLBOnEverySubmit=1`, `Miniport` отсутствует.
- Временная QDI-маска удалена: `QDI_MASK_RESTORED BOOT_RECORD=90931 STATE=KeyAbsent`. Новый wrapper `kd-dwm-save-20261205b` остановлен в `stopped`; старый `C:\kd` оставлен в безопасном `no_debuggee` (его статусный PID устарел и не соответствует живому kd-процессу).
- Чистая проверка после rollback выполнена: 1 200 аппаратных `Present`, `events_lost=0`, `DxgKrnl 540=1`, D3D9On12/Qualcomm UMD подтверждены; GPU не развалился. ETL: `context-control-measure-e73f86649c0e4ea39796149aa59bffb6/gpu.etl`, SHA256 `DC6CDB68EF453DB292D8C8AEA599ED720D46C2337A77174E0775CC8AB2D21508`.
- Единственный 540 пришёл от kernel/DxgKrnl (`PID 4`, thread 608); DWM в этой серии — PID 1532. ETW не связывает timeout с конкретным context, хотя рядом виден обычный DWM submit с буфером 3 900 Б. Первый IB не пойман. Следующий шаг — один узкий KD-запуск с точкой на первый DWM IB и заранее проверенным возвратом в обычную Windows; `boot_b` не трогать.

## 05.12.2026 03:12 +04:00 — узкий KD после чистого 540, rollback завершён

- Временный KD boot `dwm-save-20261205c` подключился (`BootId=1`), observers 16/17/18 были приняты, gate открыл один `single-1`: 60 аппаратных `Present`, D3D9On12/QCDX UMD подтверждены, DWM PID 1572.
- Короткий debug ETL целый: `events_lost=0`, `DxgKrnl 175=1381`, `177=1381`, `540` отсутствует. Preempt/SAVE marker не сработал, поэтому первый IB и его байты в этой серии не получены; результат отрицательный, не подмена прежнего 540.
- Observers сняты. После reboot через platform-tools обычная Windows подтверждена: `KERNEL_DEBUGGER_ENABLED=False`, `BootRecord=91218`, `EnableSystemCache=1`, `FlushTLBOnEverySubmit=1`; QDI восстановлен `STATE=KeyAbsent`. Run-specific KD wrapper остановлен в `no_debuggee`. `boot_b` не трогался.

## 05.12.2026 02:36 +04:00 — обычный контроль и не дошедший debug boot

- В обычной Windows при boot 90665 ограниченный DxgKrnl ETW (`context-control-measure-3ca7e14e2674417197f93e9e741721e4`) записал 180 успешных `Present`, 0 потерь и `540=0`; повтор `Windows → single` в `context-control-measure-532b4a2e6fb644f9a4b14f9d482aca9c` также дал 0 потерь и `540=0`. Полная WPR-серия была остановлена из-за свободного места C: и её временная папка удалена.
- Для одноразового захвата создан `kd-dwm-save-20261205b`; QDI-маска `0x0023fec38ff06700` временно включена при BootRecord 90665, исходное отсутствие `DxKMD\Miniport` подтверждено. Debug boot потребил one-shot BCD и дошёл только до ранней загрузки; после ~4 минут не было Winlogon/SSH/ADB. Break-in показал `kdnic!TXTransmitQueuedSends`, не GPU; `.reboot` зафиксировал `Shutdown occurred`, затем планшет вернулся в Android и был отправлен в обычный `fastboot boot`.
- На момент записи обычная Windows ещё не дала SSH/ADB/fastboot, поэтому QDI rollback не завершён. Не продолжать GPU-пробы и не оставлять это состояние без ручного контроля: при появлении Android/Windows сначала выполнить `run-qdi-setting.ps1 -Action Restore -Address 192.0.2.1 -ExpectedBootRecord <новый System boot record>`, затем проверить `EnableSystemCache=1`, `FlushTLBOnEverySubmit=1`, отсутствие `DxKMD\Miniport` и остановить новый kd-wrapper в `no_debuggee`. `boot_b` не трогался.

## 05.12.2026 01:41 +04:00 — одноразовый KD и проверка первого IB

- Signed p2j содержит SQE093, selector 0 сохраняет промежуточную позицию возобновления в DWORD. Декодер проверяет свежесть секции, base/count и bank перед пересчётом адреса. Для определения команды нужны подтверждённые байты того же IB и границы PM4-пакета. Старый QDI 7180 связан с C, но текущий replay-валидатор отклоняет этот образец из-за отсутствия полного первого пакета верхнего кольца. [Разбор](gpu-stabilize-followup-20261204/RESULT.md#позиция-первого-ib-по-sqe093) · [Проверки](gpu-stabilize-followup-20261204/test_first_ib_replay.py).
- Один явно согласованный временный KD boot 90524. Подготовлен наблюдатель с проверкой F+0x54, H и неизменной пары алиасов. Три пробника завершили по 60 аппаратных `Present`, ETW без потерь, `540=0`, ни одной DWM-очереди по 3 900 Б. Оба наблюдателя завершились без подходящего хита и сняли точки. Живого SAVE в этой серии нет. [Серия](gpu-stabilize-followup-20261204/context-control-measure-bf8e51d95f2f477caed2f5c40609fba0/first-ib-timing.json) · [Проверки и выход KD](gpu-stabilize-followup-20261204/kd-dwm-save-20261205a/save-consumer.log).
- Возврат в обычную Windows подтверждён по SSH, System boot record 90665, KD выключен и локально остановлен. Полные SHA-256 p2j и qcsmmu совпали с исходными, `EnableSystemCache=1`, `FlushTLBOnEverySubmit=1`, `Guard=0`. `boot_b` не затрагивался. [Возврат](gpu-stabilize-followup-20261204/kd-dwm-save-20261205a/boot-normal.log) · [Состояние](gpu-stabilize-followup-20261204/kd-dwm-save-20261205a/ordinary-readback.log).

## 05.12.2026 01:12 +04:00 — ранний DWM и 75 секунд аппаратной отрисовки

- В семи прежних ETL среди 10 911 однозначных DWM submit все восемь пакетов 3 900 Б оказались первым незавершённым fence при `540`. В тех же контекстах ранее нормально завершались пакеты до 5 064 Б. В загрузке 90381 два новых `540` привязаны к DWM head `3142/4096` размера 3 900 Б. Соответствующий DWM submit начинается на очереди до первого `CreateWindowEx` в оконном контроле и до фабрики D3D9On12 в аппаратном контроле. [Замеры](gpu-stabilize-followup-20261204/RESULT.md#первый-буфер-dwm-и-фазы-запуска).
- Однократные контроль PowerShell, пустые окна без D3D9 и отдельная загрузка `d3d9.dll` прошли чисто. В коротком сравнении двух способов загрузки DLL `540` не было ни в одном из трёх прогонов. Отдельная длительная аппаратная проверка выполнила 1 200 `Present` за 74,934 с, ETW без потерь, `540=0`. Ранний запускной сбой пока остаётся воспроизводимым. [Длительный прогон](gpu-stabilize-followup-20261204/context-control-measure-ce8aca0bc7a242d896b0f82ac7c88056/steady-timing.json).
- Windows осталась на boot 90381, `EnableSystemCache=1`, `FlushTLBOnEverySubmit=1`, `Guard=0`. `boot_b` не трогали. Подготовлен и офлайн проверен отдельный wrap-пресет для кольца, который не применяется текущим runner. Для точной позиции нужны свежий SAVE именно зависшего контекста или состояние до вытеснения, связанное с его IB. [Состояние](gpu-stabilize-followup-20261204/context-control/post-tests-state.log) · [Генератор](gpu-stabilize-followup-20261204/build-preempt-observer.ps1).

## 05.12.2026 00:44 +04:00 — Windows после BSOD 0xFC

- Пользователь видел `ATTEMPTED_EXECUTE_OF_NOEXECUTE_MEMORY` и `mrxsmb.sys`. После ручного Fastboot принята одна временная загрузка bdfsid. Windows доступна по SSH, System boot record 90381, KD выключен. SHA-256 QCDX p2j и qcsmmu совпали с базой, `EnableSystemCache=1`, `FlushTLBOnEverySubmit=1`, `Guard=0`, `DxKMD\Miniport` отсутствует. `boot_b` сохранился. [Состояние](gpu-stabilize-followup-20261204/kd-dwm-qdi/recovery-state.log) · [Драйверы](gpu-stabilize-followup-20261204/kd-dwm-qdi/recovery-p2j-state.log).
- В System событие `Kernel-Power 41` с `BugcheckCode=0`, а `volmgr 46` сообщает об отказе инициализации дампа. `MEMORY.DMP` и `Minidump` отсутствуют. Настроен `C:\DedicatedDump.sys`, файл отсутствует, `C:\pagefile.sys` активен. Причина BSOD по стеку остаётся неизвестной. [Журнал](gpu-stabilize-followup-20261204/kd-dwm-qdi/recovery-bugcheck.log) · [Настройки дампа](gpu-stabilize-followup-20261204/kd-dwm-qdi/recovery-dump-settings.log).

## 05.12.2026 00:25 +04:00 — QDI с парой submit, проверка возврата

- В отладочной загрузке 90250 пойманы до вытеснения `3027/3028`, `4067/4068`, `5169/5170`. RAM-тень RPTR у аргументов первого IB, post-IB CCU и EOP стоят на предыдущем fence. ETW видит два `540`, у `5169/5170` владелец `dwm.exe` PID 1596 и буферы 3 900/920 Б. [Серия](gpu-stabilize-followup-20261204/RESULT.md#qdi-до-вытеснения-в-загрузке-90250).
- Снимок QDI на входе в `PreemptCommand` связал `7180` и `7181` с одним C при `completed=7179`. В послевытесняющем хвосте pseudo id1 `7181` равен `0x8002fd3000`. Поздняя проверка условий чтения SAVE завершилась без снимка. WPR вернул `0x80071069` на сохранении ETL этого повтора. [QDI](gpu-stabilize-followup-20261204/kd-dwm-qdi/qdi-target-match.json) · [CP](gpu-stabilize-followup-20261204/kd-dwm-qdi/after-qdi-final.json).
- Штатный bit53 включён в `EvtLogMask` по `M+0x1c6bb0`. Временный `EvtLogQdiMask` влияет на соседнее поле и был удалён, исходное отсутствие `DxKMD\Miniport` подтверждено под 90250. `EnableSystemCache` и `FlushTLBOnEverySubmit` удерживались в `1`. Точки KD сняты, одноразовая запись BCD уже потреблена. Fastboot принял временный bdfsid для обычного загрузчика. За 240 секунд SSH не подтвердил новый Windows boot record. Пользователь затем сообщил, что на экране BSOD. Код сбоя ещё не получен. Локальный KD остановлен в `no_debuggee`. `boot_b` не трогали. [Откат реестра](gpu-stabilize-followup-20261204/kd-dwm-qdi/qdi-restore.log) · [Возврат](gpu-stabilize-followup-20261204/kd-dwm-qdi/boot-normal.log).

## 05.12.2026 00:03 +04:00 — прогресс IB DWM, возврат и подготовка QDI

- До вытеснения в трёх случаях `F+0` указывал первый незавершённый токен, а post-IB CCU timestamp и EOP оставались предыдущими. Тень RPTR находилась около дескриптора IB. У первых DMA 2947/4117/6235 явный `CP_SMMU_TABLE_UPDATE`; у раннего DWM 2390 перед IB был явный `WAIT_REG_MEM(TLBSTATUS)`. Нельзя свести симптом к одной явной команде ожидания. ETW третьего случая точно привязал 6235/6236 к DWM, 3 900/920 Б. Аппаратный `IB1_BASE` после вытеснения может быть восстановлен SQE, поэтому место исполнения до переключения остаётся открытым. [Замер](gpu-stabilize-followup-20261204/RESULT.md#прогресс-gpu-у-входа-в-ib-до-вытеснения).
- Возврат подтверждён по SSH, Windows System 90109, текущие `p2j` и SMMU, `EnableSystemCache=1`, `FlushTLBOnEverySubmit=1`, KD остановлен. `boot_b` не затрагивался. Первую ETL потеряли при сохранении из-за места, повторная запись в памяти сохранена. [Состояние](gpu-stabilize-followup-20261204/kd-dwm-progress/ordinary-after.log).
- SQE штатно сохраняет секцию с IB1. Подготовлены декодеры и наблюдатель для сопоставления C по QDI event `0x35`. Ключ `DxKMD\Miniport` отсутствовал. Фактическую маску для raw logger уточнила следующая серия. [Формат и ограничения](gpu-stabilize-followup-20261204/arm64/PREEMPT-SAVE-P2J.md) · [Проверка ключа](gpu-stabilize-followup-20261204/kd-dwm-progress/qdi-layout-current.log).

## 04.12.2026 23:33 +04:00 — DWM до вытеснения, A/B FlushTLB и откат

- Сбой воспроизвёлся без игры в `dwm.exe` при прогреве окон x86 D3D9On12. В отдельной согласованной сессии KD у DWM `2390` до вытеснения записан старт, completion остался `2389`, в CPU-кольце есть EOP `2390` и `TLBSTATUS` wait перед его IB. После запроса вытеснения кольцо уже пусто и completion по-прежнему `2389`. Это локализует путь и не устанавливает конкретную точку остановки. Возврат в обычную Windows после KD подтверждён записью System 89554. [Снимки и ETW](gpu-stabilize-followup-20261204/RESULT.md#один-снимок-dwm-до-и-после-вытеснения).
- `GRAPHICS\FlushTLBOnEverySubmit` и `EnableSysCacheForGpuhtw` читаются через обёртку, добавляющую префикс `GRAPHICS`. Отдельный A/B `FlushTLBOnEverySubmit` дал `0 → 1` событий `540` в одинаковых сериях из трёх проб. Более ранний A дал 3. В B повторилась пара DMA DWM 3 900/920 Б, в кадрах Параметров отличий в выбранных областях нет. Откат проверен после новой обычной загрузки 89833. Тот же `p2j`, `EnableSystemCache=1`, `FlushTLBOnEverySubmit=1`, KD выключен. Вариант `0` не оставлен. [Измерения A/B](gpu-stabilize-followup-20261204/RESULT.md#ab-flushtlboneverysubmit) · [Состояние после отката](gpu-stabilize-followup-20261204/flush-tlb-R-state.log).

## 04.12.2026 22:32 +04:00 — снимок CP до сброса и возврат в обычную Windows

- После согласованного одноразового выбора KD два запуска NFSU воспроизвели `540` на 0/0. При втором снимке `4878` записал начало, завершение осталось на `4877`, последний отправленный — `4879`. Снимок пришёл после запроса вытеснения. Последний пакет в хвосте кольца мог быть пропущен условно, причина остановки первого пакета остаётся открытой. Музыка меню слышна при статичном изображении. Рабочий заезд пока не получен. [Трассы и границы вывода](gpu-stabilize-followup-20261204/RESULT.md#что-показала-одноразовая-загрузка-с-kd).
- Обычная Windows снова подтверждена по SSH, свежая запись System 89272, KD выключен. Тот же `p2j`, SMMU и `EnableSystemCache=1` сверены. Временная команда `fastboot boot` использована для загрузки, операций с `boot_b` не было. [Состояние](gpu-stabilize-followup-20261204/normal-p2j-state.json) · [Загрузка](gpu-stabilize-followup-20261204/boot-normal.log).

## 04.12.2026 22:22 +04:00 — одноразовая загрузка bdfsid, офлайн-сборка

- Собраны ARM64-селектор, последний переход к точному `bdfsid` и UEFI-проверка `boot_b` только чтением. Модель одного запуска, ARM64-эмуляция и 11 тестов Block I/O прошли. Для цельного образа elish остаются канал одноразового запроса через рестарт и подготовка безопасного перехода с байтами из B. Загрузочного образа и новой APK пока нет, к планшету не обращались. [Артефакты и граница готовности](towin-loader-20261204/SPEC.md).

## 04.12.2026 21:45 +04:00 — повторный сбой NFSU на `p2j`

- На `EnableSystemCache=1` без перезапуска сняты два комплекта ETL с GPU и QCDX/WPP. При запуске NFSU снова сработал `540` на 0/0, fence 4645 → 4647 и `c0000005` в `d3d9on12.dll`. Восемь ISR графической обёртки до таймаута не привязаны к этим fence. [Данные прогона](gpu-stabilize-followup-20261204/RESULT.md#что-воспроизвелось).
- Штатный CP-снимок подтверждён по PE и стекам A/R до `ResetEngine`. Значений снимка в ETL нет. Состояние и условия на тот момент приведены в отчёте. [Условия запуска](gpu-stabilize-followup-20261204/RESULT.md#условие-для-следующего-запуска).

## 04.12.2026 21:24 +04:00 — уточнение следующего GPU-замера

- Пересопоставление `175/177` по контексту, fence и sequence подтвердило одинаковый `hContext` у первого затронутого data submit и непосредственно предыдущего в 17 из 33 эпизодов B. В восьми наблюдается смена, в восьми данных для сопоставления недостаточно. Следующий полезный замер на текущем `p2j` и `EnableSystemCache=1` — состояние `RPTR/WPTR` и fence до сброса. В PE `p2j` проверены совпадающие с `p1x` диапазоны штатного сборщика состояния CP. Для живой проверки нужен отдельный допуск на KD. [Данные и критерий](gpu-swarm-20261204/system-cache-live-20261204/RESULT.md#следующая-проверка).

## 04.12.2026 21:15 +04:00 — живой A/B System Cache

- На том же `p2j` и `qcsmmu` изменение только `GRAPHICS\EnableSystemCache` дало `DxgKrnl 540` **1 → 33 → 2** в A (`1`), B (`0`) и после согласованного возврата к `1`. В 60 с покоя соответственно **0 → 22 → 1**. Сигнатура 0/0 и разница fence 2 во всех трёх захватах. Хеши и контрольные параметры совпали. [Границы измерения и трассы](gpu-swarm-20261204/system-cache-live-20261204/RESULT.md).
- После отката Windows на `p2j`, загрузка 21:09:13 +04:00, System record 88982, `GRAPHICS\EnableSystemCache=1`. Использовалась временная загрузка, `boot_b` не трогали. [Состояние](gpu-swarm-20261204/system-cache-live-20261204/R-state.json) · [Рестарт](gpu-swarm-20261204/system-cache-live-20261204/boot-R.log).
- Полосы видны в исходном захвате «Главная» Параметров. В B Проводник перекрыл Параметры, поэтому действие DWORD на полосы из A/B не установлено. [Снимок A](gpu-swarm-20261204/system-cache-live-20261204/A-settings.png) · [Снимок B](gpu-swarm-20261204/system-cache-live-20261204/B-screen.png).

## 04.12.2026 20:37 +04:00 — GPU Swarm, офлайн-сверка

- Во всех семи `DxgKrnl 540` на движке 0/0 разность fence равна двум. В шести эпизодах видна смена `hContext` перед первым проблемным submit. Для рабочего стола 04.12 стек подтверждает `DxgkDdiResetEngine`. Для обеих NFSU `467` относится к `hDevice` игры до падения. Данных о продвижении аппаратного кольца и доставке IRQ до таймаута недостаточно. [Итог и источники](gpu-swarm-20261204/SYNTHESIS.md#трассы-dxgkrnl).
- Старый `system-cache-ab-20261204.ps1:20–21` пишет оба значения в `GRAPHICS`. Позднее подтверждено, что `p2j` читает также GPUHTW и `FlushTLBOnEverySubmit` через префикс `GRAPHICS`. Состояние первого A/B с изменением одного `EnableSystemCache` вынесено выше. [Проверка префикса](gpu-stabilize-followup-20261204/arm64/FLUSH-TLB-P2J.md) · [История A/B](gpu-swarm-20261204/SYNTHESIS.md#следующий-эксперимент-после-допуска).
- `p1w` резервирует 18/22 DWORD и покрывает эмиттер 13/17 DWORD с обрамлением. `p2k-renderkm` меняет два аргумента, которые пропускаются при `MdlFlags & 5`. Кандидат остаётся офлайн до проверки попадания в ветку и атрибутов страниц. [Сверка ARM64](gpu-swarm-20261204/verifier/ARM64.md).

## 04.12.2026 20:35 +04:00 — проверка вариантов без B
- Проверены варианты без B. Recovery на elish использует штатный Android kernel, в нём выключен `KEXEC`. QuickBoot стороннего APK переписывает активный `boot`. Для одного планшета найден кандидат на разработку с комбинированным `boot_a`, Android по умолчанию и отдельным одноразовым запросом. Запуск через второй Android по OTG использует проверенный механизм `fastboot boot`, но с телефоном ещё не испытан. Кнопка 2.2 остаётся диагностической. [Сверка альтернатив и приёмка](towin-standalone-20261204/SPEC.md#запуск-с-одного-планшета-без-b).
- Повторная сверка только чтением подтвердила Android A, подготовленный `bdfsid` в B и прежнюю GPT. Разобран LinuxLoader из ABL, хеш которого совпал с обоими установленными ABL. Обычная загрузка выбирает слот по атрибутам GPT, а команды перезагрузки и `misc` не дают разового выбора B. В ядре Android выключен `KEXEC`. Автономный запуск из B с возвратом в A не подтверждён, проверочного рестарта и новой APK не было. [Разбор и материалы](towin-standalone-20261204/SPEC.md#проверка-разового-выбора-b-на-установленном-abl).
- Один контрольный рестарт через ПК прошёл полностью: Windows → Android `elish/ELISH_SERIAL` → Fastboot → временный `bdfsid` → Windows. Новая запись загрузки 88578 вместо 88440, загрузка в 19:47:07. Рабочий стол виден на снимке и подтверждён пользователем на физическом экране. Adreno OK, реестр без правок. [Журнал](gpu-nfsu-plan-20261125/reboot-control-20261204-194549.log) · [Снимок](gpu-nfsu-plan-20261125/reboot-control-20261204-194549-desktop.png).
- Для варианта без ПК пользователь выбрал ручную кнопку в Android. Android загрузился в слоте A. [Диагностика 2.2](towin-diagnostic-20261204/out/elish-slot-diagnostic-2.2.apk) установлена и сверена по SHA-256 на планшете. В B подготовлен точный `bdfsid`. Полный бэкап сохранён, откат проверен реальной записью с полным SHA-256, затем `bdfsid` записан повторно. GPT и активный A прежние. Для кнопки нужен проверенный разовый выбор B с последующим возвратом в A. [Подготовка B и откат](towin-standalone-20261204/SPEC.md).
- Предыдущий чёрный экран последовал за запросом `shutdown.exe` (User32 1074). Источник команды не определён, последняя ETL отсутствует. [Разбор](gpu-nfsu-plan-20261125/SPEC.md).
- NFSU дважды упала до заезда с `0xc0000005` в `d3d9on12.dll+0x5e518`. Перед обоими падениями ETW подтвердил таймаут 540 по пакетам игры, полный сброс адаптера не зафиксирован. Для DWM 4855/4856 до таймаута нет 177, запись аппаратных ISR отсутствует. [Разбор GPU](gpu-nfsu-plan-20261125/SPEC.md).

## GPU — следующий контроль

- После отдельного допуска сверить хост ARM64, `LastBootUpTime`, хеши `QCDX` и `qcsmmu`, `TdrLevel`, `TdrDelay/TdrDdiDelay`, настройки DCVS и DWORD из протокола GPU Swarm. Зафиксировать начальный срез System, WER и дампов. [План прогона](gpu-swarm-20261204/SYNTHESIS.md#следующий-эксперимент-после-допуска).
- Записать ETW с подтверждённым фокусом. Сделать минимум три перехода Проводник → Блокнот и три обратных, затем контроль без переключений. Сверить время фокуса и интервалы между кадрами, наличие стопоров и артефактов, новые DxgKrnl 540, Display 4101, WER и BugCheck. Ранее все четыре 540 пришли от движка 0/0. В каждом случае последний завершённый fence отставал от последнего отправленного на два. Для причины нужна независимая отметка прогресса GPU или уведомление минипорта до 540. [Первое событие](explorer-lag-20261125/dxgkrnl-engine-timeout.xml) · [Три повтора](explorer-lag-20261125/animation-ab-driven-timeouts.xml) · [Разбор](explorer-lag-20261125/SPEC.md).
- При стабильном рабочем столе выполнить один управляемый заезд NFSU, минимум 60 секунд непрерывного рендера после появления машины на трассе. Записать интервалы между кадрами и видимые стопоры, проверить новые графические события. При сбое зафиксировать время и PID, сохранить ETL и свежие события, при падении собрать доступный дамп. По результату решать, какой участок драйвера исследовать. [Критерии NFSU](gpu-nfsu-plan-20261125/SPEC.md#критерии-следующего-прогона) · [Короткие аппаратные D3D-тесты](gpu-validation-20261125/RESULT.md).

## APK — следующий контроль

- Для рабочей кнопки подтвердить доставку и погашение запроса, подготовку `bdfsid` из B, переход в Windows и штатный рестарт обратно в Android A. На текущей конфигурации доступен проверенный временный запуск `bdfsid` через ПК. [Офлайн-загрузчик и критерии](towin-loader-20261204/SPEC.md#граница-готовности) · [Скрипт загрузки с ПК](towin-20261203/boot-windows.ps1).
- 2026-12-05 14:46 +04:00 — targeted SAVE `kd-dwm-save-20261205e` поймал
  `completed=2976 / started=2977 / submitted=2978`, первый DWM IB
  `GPU VA=0x2902580000`, `975 DWORD = 3900 Б`; перед ним виден `WAIT_REG_MEM`
  `0x2a1fd`, SMMU-root update в этом окне отсутствует. Контрольные прогоны
  single/alternate/single прошли по 60 Present. QDI ring записан, но текущий
  boot не содержит валидной записи subtype 1/3 для token 2977, поэтому SAVE не
  дал тело IB/активную PM4-команду. Следующий узкий путь — перехват CPU-адреса
  IB в `qcdxkm8250+0x1bfe0/+0x1dd60` либо ранний GPU-VA→RAM walk; cache/TLB
  менять нельзя. Rollback чистый, baseline сохранён, `boot_b` не трогался.
# 2026-12-07 — QCA6390 power-cycle startup service installed; hardware test pending
# User authorized Windows-only offline installation through MassStorage. Same-release signed elishpcie helper is demand start, Mode=0x20. New ARM64 SCM service ElishWifiStartup starts PowerShell Wi-Fi retry; hardware path is gated on present exact PCI subsystem and Code 10, maximum five retries, Mode=0x1000 then restore/reenable. Building and mock reset/healthy-path test passed. Verified deployed hashes and SYSTEM backup in clean-install-20261206/wifi-startup. Installer removed Windows drive letter; EFI/BCD/Android untouched. Await physical reboot from MassStorage, temporary UEFI and network visibility/desktop. To diagnose, pull Windows/elish-wifi-startup.log through collect-setup-logs-adb.ps1.

# 2026-12-07 — QCA6390 auto-recovery worked on tablet; OOBE rename requested restart
# ADB logs setup-adb-20261207-114435 show ElishWifiStartup ran three reset attempts and reached WIFI_READY_AFTER_RESET=3. Re-read all three deployed file hashes after Windows boot and matched. OOBE User32 1074 requested a restart after computer name changed ELISH -> EL; EventLog 6006 shows clean shutdown. Temporary UEFI restarted from Android. Suggest skipping PC name screen if shown again, verify OOBE desktop and cable separately.

