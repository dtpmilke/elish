# E1g — E1f + реестр DxKMD\VIDEO\DisableVideo=1, 2026-11-11 23:00–23:20 (допуск «да го»)

p1c (DriverStore sha1 52AD1A14…, сверено на планшете), UEFI e95616d9. ESP 99c0ef75… → 044acd31… (work/runs/esp/esp-live-1111-2300.img / esp-fixed-1111-2300.img), ESP_WRITE_VERIFIED. Пресет preset-e1f-dcvs.kd (SECMODE-EMIT исправлен на `r lr`), все строки rc=0, g 23:04:43.
До запуска: QCDX Start=4, armed=старый (22:28:16 от E1f), Guard=0, ключа DxKMD не было. Запись: HKLM\SOFTWARE\QCOM\Drivers\DxKMD\VIDEO DisableVideo=1 (REG_DWORD, Flush, перечитано). gpu-arm 23:09:51 (один).
Сырые: e1g/ (reg-before/reg-write, gpu-arm.txt, kd-gpu-arm.log, kd-lm.txt, kd-devnode.txt, dev-after.txt, keys.txt, logs.txt, dx549.txt).

## Факты
1. После arm в kd НЕТ ни одной точки: ни [PATCH] (hw-init 0x1de28), ни [IDLE-RET], ни [SA-DDI-RET] (dxgkrnl!DpiFdoStartAdapter+0x900, разрешена, в этой загрузке дважды сработала на старте BasicDisplay с w0=0). Строк о загрузке/выгрузке qcdx kd не печатал.
2. Break-in (`lm`): qcdxkm8250.sys в «Unloaded modules» (fffff801`c6050000) — модуль загружался и выгружен. `!devnode`: State=Removed, Prev=RemovePendingCloses, Problem=CM_PROB_FAILED_POST_START (43), ProblemStatus 0.
3. DxgKrnl-Admin 549 в 23:10:32 (через ~41 с): **Status=c00000bb (NOT_SUPPORTED), FailureReason=15**, без 457 «Start Device Failed». Все прежние прогоны (11-10…11-11 21:32): FailureReason=1, Status c0000001/c000000d, с 457. Kernel-PnP 1011 по GPU0 в то же время.
4. «Status OK» через 15 с после restart-device — как и раньше ложный (gpu-kd-run RESULT: адаптер стартует асинхронно).
5. DisableVideo читается в 0x2948b0, вызов из 0x293eb4 — ВНУТРИ DDI StartDevice (0x2934b0..0x294858), до hw-init. Т.е. если бы DDI StartDevice вызывался, [SA-DDI-RET] сработала бы при любом статусе.
6. Побочно: в программном ключе Class\{4d36e968…}\0002 уже есть DisableVideo=1, DisableDCVS=1, ForceSeamlessBootTransition=1 (были и в E1f, видео-блок тогда всё равно шёл → драйвер их по этим именам оттуда не берёт или берёт в другом месте).

## Вывод (гипотеза)
Отказ сменил стадию: dxgkrnl снял адаптер по причине 15 со статусом NOT_SUPPORTED, не дойдя до возврата StartDevice через +0x900 (или StartDevice шёл другим путём dxgkrnl). Связь с DisableVideo не доказана: другое отличие от E1f — BSOD 0x124 в старте qcdx на прошлой загрузке (возможна память dxgkrnl/PnP о сбое).
НЕ установлено: что такое FailureReason 15 в dxgkrnl 26100; вызывался ли DDI StartDevice; встали ли точки qcdx (после выгрузки bl всё равно показывает u).

## Состояние
Планшет в Windows под kd (running). qcdx выгружен, QCDX Start=4. **DisableVideo=1 остаётся в HKLM\SOFTWARE\QCOM\Drivers\DxKMD\VIDEO** (откат: e1g-reg.ps1 -Remove). kd не убивать; закончить = `shutdown /r`.

## Следующее
- Офлайн: в dxgkrnl (публичные символы) найти, где пишется 549 с FailureReason=15 / c00000bb.
- По допуску — второй arm в этой же загрузке с ловушками: `sxe ld:qcdxkm8250` (остановка на загрузке, точки ставить тогда, PAGE в памяти), bp на вход DpiFdoStartAdapter и DDI-входы qcdx (AddDevice/StartDevice), чтобы увидеть, где именно отказ. Либо отдельной загрузкой без DisableVideo (контроль: повторится ли reason 15 после BSOD-загрузки).

## Финал загрузки (23:16–23:46)
- После `g` 23:16 и чтения журналов по SSH (до ~23:19) — обёртка kd и kd.exe на ПК исчезли без записей (out.log стоп 23:19:18, status.json 23:23, State «running»); планшет пропал из сети (ping: узел недоступен, SSH таймаут). Второй arm (допуск «го дальше») НЕ выполнен — break-in не принят (обёртки нет).
- Пользователь: планшет завис, ушёл в перезагрузку → Android 23:45:53 (adb ELISH_SERIAL device).
- Причина гибели обёртки не установлена (зависание цели и смерть kd — что первично, неизвестно). Перед следующей отладочной загрузкой — свежий kd-start.ps1 (сейчас не запущен).
- В реестре Windows остаётся DxKMD\VIDEO\DisableVideo=1 (Flush был; .reboot не использовался, но сброс жёсткий — перечитать при следующей загрузке). QCDX Start=4.
