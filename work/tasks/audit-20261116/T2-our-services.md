# T2 — наши службы и драйверы, работающие рядом с GPU/GMU

Дата: 2026-11-16. Метод: только чтение исходников, INSTALL/REPORT, CHECKPOINT/NEXT/PLAN и скриптов; устройство не трогалось. Состояние «установлен сейчас» подтверждено только записями до 16.11 20:58 (E1df); это отмечено как [г].

## 1. Таблица служб

| Служба / драйвер | Старт и состояние (последняя запись) | Что делает, период | MMIO / риск для GPU |
|---|---|---|---|
| **elishtsens** (tc3 7b4fd8ec) | Установлен 06.11 13:28 (CHECKPOINT:270, :291); ThermCtl=1 (CHECKPOINT:268). Упоминается 14.11 как живой (NEXT:210) [г: текущий ThermCtl не проверен] | Таймер = `ThermCtl ? TICK_SEC : POLL_SEC` (thermal-ctl3/src/elishtsens.c:567-569): **при ThermCtl=1 период 1 с**. TSENS-опрос каждые 2 с (:48). **EpssRewrite каждый тик 1 с: безусловная запись +0x320 (perf state) трёх доменов EPSS** (:339-360). | Чтение TSENS SROT 0xC222000/0xC223000, TM 0xC263000/0xC265000 (только чтение). Запись EPSS 0x18591000/0x18592000/0x18593000 + 0x320. **Главный кандидат на 1-Гц-периодичность.** |
| **elishepss** (data\share) | Start=4 при ThermCtl=1 (CHECKPOINT:268; tc3 заменяет его) | Таймер 1 с (elishepss.c:122-123). Запись +0x320 **только при несовпадении** (:54-55) → в установившемся режиме почти без записей. | Чтение LUT +0x100, enable +0x000; запись +0x320 только при расхождении. Риск низкий, но 1 Гц. |
| **elishnt** (r10 451A03D3) | Установлен (CHECKPOINT:368). Сейчас: [г] работает | Поток опроса: **IntervalMs=500 при включённом экране** (src/elishnt.c:9-27; INSTALL.md:128); при погашенном — sleeptick 30 с. Читает глобалы ntoskrnl PPM/PDC (без MMIO). | Нет MMIO; но 2 пробуждения/с потока при экране on — влияет на простой CPU/DRIPS, косвенно на переходы GPU. |
| **elishgpu** (A/B, sha aced5614) и **elishgpu-d** (этап D) | Этапы A/B пройдены 07.11 (CHECKPOINT:332); сейчас [г] не установлен/не проверен | **Один снимок на Start**, без таймера/DPC/опроса (elishgpu-d/src/elishgpu.c:9). | MMIO GPU_CC 0x03D9xxxx, GMU 0x0AF0xxxx, DSI/INTF 0x0AE6xxxx [г по адресам]. Риск только при Start: чтение блока, который может быть погашен (уже гейтится GDSC). Не периодичен. |
| **elishobs** | Статус [г] не подтверждён (INSTALL: «первый запуск под kd») | OneShot=1 (elishobs.c:30): один снимок при Start. | Чтение cmd-db, PDC 0xB220000, AOSS QMP 0xC300000. Не периодичен. |
| **elishsleepst** (db87b1d1) | Подписан; ставился с OneShot=0 (6.11 12:23, опрос 30 с); в подписи OneShot=1 (SIGNED.md) [г] | Таймер POLL_SEC через KeSetCoalescableTimer (elishsleepst.c:534-535), DPC→work item. | Чтение RPM stats 0xC300000 (+0xC3F0004/+0xC3F001C), master 0xB221200. Только чтение; при OneShot=0 — 30 с. |
| **elishbat** (chg-ctl6 1208e38f) | Установлен (CHECKPOINT:291) | POLL_SEC=15 (fixes/elishbat/elishbat.c:15, :377). | SPMI/TLMM 36,37,28,29 (зарядка). Не GPU, не 1 с. |
| **elishbl** (bl2 a7e4951e) | Установлен 05.11 12:07 (CHECKPOINT:156) | Без таймера; по событию (\Callback\PowerState, gDispOff — elishbl.c:30, :154). I2C KTZ8866 через TLMM GPIO60/61 (:4). | Пины TLMM, не GPU-блоки. Риск: запись I2C в момент смены питания дисплея. |
| **nvtbb-disp** (тач, d0fix/idlepoll) | [г] версия на устройстве не подтверждена (rel12 / atomic / disp) | Опрос тача bit-bang по GPIO8+; NVT_FIX_IDLEPOLL 60 мс (nvtbb-disp/nvtbb.c:57-76); **NVT_FIX_D0 — ExSetTimerResolution 1 мс** (:58). | TLMM, не GPU. 1-мс таймер мешает DRIPS (их же заметка). |
| **elishusb** | USB-контроллер ACPI\QCOM0597\0 отключён (NEXT:135, 17:22 15.11) | Опрос PollMs (elishusb.c:216), DWC3/QS PHY. | Не GPU. Сейчас, вероятно, неактивен. |
| **elishlink.exe** | Пользовательская служба USB-моста, A4/A5 | WaitFor 1000 мс (elishlink.c:518), Sleep(10). | Не GPU; при отключённом USB простаивает. |
| **elish-gpu-wd** (сторож) | Задача планировщика, SYSTEM, при старте (install-watchdog.ps1:4-5). Каждую загрузку ставит QCDX Start=4 (gpu-watchdog.ps1:6). | Цикл 60×10 с; если есть C:\elish\gpu\armed и нет gpu-ok через 10 мин после mtime armed → **pnputil /disable-device DEV_253A**, **shutdown /r /t 30** (gpu-watchdog.ps1:14-23). | Не MMIO. Сам отключает GPU0 и перезагружает. |

## 2. Сторож и E1df

- [факт] gpu-arm.ps1 (work/dev/fixes/scripts, стр. 13-15): пишет armed, запускает задачу elish-gpu-wd, ставит QCDX Start=3, перезапускает устройство, затем Start=4 через ~15 с.
- [факт] E1df: arm в 20:31:51 (PLAN.md:638); прогон шёл до 20:57 (PLAN.md:642-643) — **более 10 мин после arm**. В записях нет срабатывания сторожа (ни disable, ни reboot). Значит либо gpu-ok был создан, либо сторож не взводился. [неизв.] Проверить на планшете C:\elish\gpu\log.txt и наличие gpu-ok при следующем сеансе Windows (readback-копия log.txt заканчивается 15.11 14:13).
- [факт] install-watchdog.ps1:7-9 ставит TdrDelay=20, TdrDdiDelay=30, TdrLimitCount=1. При 15 TDR за 19 мин это не сработало как «один TDR» — значения, вероятно, не применены или перезаписаны [неизв.].

## 3. Вывод: что проверять и что отключить

Единственная переменная с периодом 1 с и безусловной записью в железо, которая не относится к GPU-блоку напрямую, — **EpssRewrite elishtsens при ThermCtl=1** (запись +0x320 каждую секунду). Период 1 с совпадает с таймером elishepss/elishtsens; совпадение с F0↔F1 ~1,06 с [г] — пока гипотеза, сдвиг 6% не объясняется фиксированным таймером.

Контрольный прогон (одна переменная):
1. Проверить состояние (чтение, без изменений): `reg query HKLM\SYSTEM\CurrentControlSet\Services\elishtsens /v ThermCtl`; `sc qc elishepss`; `sc query elishtsens`; `schtasks /query /tn elish-gpu-wd`.
2. Изменить только ThermCtl: `reg add HKLM\SYSTEM\CurrentControlSet\Services\elishtsens /v ThermCtl /t REG_DWORD /d 0 /f`. ThermCtl читается при Start (tc3:545), поэтому нужна перезагрузка отладочной загрузкой по debug-cycle (координатор). EPSS тогда не трогается вообще (ThermCtl=0, tc3 комментарий), CPU остаётся на последней ступени.
3. Не отключать elish-gpu-wd (единственный предохранитель) без ручного наблюдения; ответственность за gpu-ok — у пользователя.
4. Второй кандидат, если 1-Гц-версия не даст эффекта: elishnt (500 мс при экране on): `sc config elishnt start= disabled` — отдельным прогоном.

Не трогать в этом прогоне: elishgpu/-d (одноразовые), elishobs, elishsleepst, elishbat, elishbl, elishusb (USB выкл.), elishlink.

Ограничения: версии на планшете не проверялись (нет доступа по правилам). Все «установлен» — по журналу, до 16.11.
