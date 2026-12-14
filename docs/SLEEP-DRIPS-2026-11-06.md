# Сон / DRIPS на elish — итог 2026-11-06/07 (читать вместе с концом CHECKPOINT.md)

## Где мы
Ядро Windows уже **признаёт** глубокий сон (PpmDripsStateIndex=2, PopDeepSleepDisengageReasonMask=0,
PopPdcIdleResiliency=1, PopDeepSleepIsEngaged=1 примерно через 60 с после входа в Modern Standby),
но **платформа физически в сон не уходит**: счётчики AOP/AOSS (aosd/cxsd/ddr, RPMh APSS) нулевые —
это настоящие нули (elishsleepst читает верные адреса, проверено по DT и ядру Xiaomi), а расход на батарее
1,3–1,5 Вт (DRIPS был бы <0,3 Вт).

## Что установлено (с доказательствами)
1. Держатель платформенного состояния platform.DRIPS (индекс 2) — компонент 0 PoFx-устройства `\_SB.UR18`
   (ACPI\QCOM2518\12, UART COM1, DripsRequiredState=1), потому что его держит Bluetooth (BTH0 ACPI\QCOM2571,
   `_DEP` на UR18). Поймано в `PopPepInitializeVetoMasks` (единственный вызов с маской 0x4). Из 33 PoFx-устройств
   только у него DripsRequiredState ≠ 0xFFFFFFFF.
2. С отключённым Bluetooth (`pnputil /disable-device`) счётчик состояния DRIPS падает до 0 при входе в сон,
   бит 6 DisengageReason снимается.
3. kd несовместим с глубоким сном (сброс платформы через 2 с после входа / 0x109). DRIPS мерить БЕЗ kd.
4. Драйвер-наблюдатель `elishnt` (work\dev\elishnt, подписан, установлен) читает nt-глобалы без kd:
   журнал `C:\Windows\elishnt.log`. Правки раундов 1–4 прошли независимую проверку.
5. Вклад звука ≈0,15 Вт (сон 192 с, 1,31 Вт против 1,46 Вт).
6. ETW Kernel-Pep не показывает PlatformIdleTransition (qcpep эмитит только внутренние устройства).

## Текущее состояние планшета (на 2026-11-07 ~02:30)
- Bluetooth ОТКЛЮЧЁН (ACPI\QCOM2571\2&daba3ff&0, QCA_SHB\UART_H4_CHE\3&3953b287&0&4097). Включить:
  `pnputil /enable-device …` (оба InstanceId).
- Звук включён (ACPI\ELSH3541\0).
- `elishnt`: Start=4 (disabled) — вернуть `sc config elishnt start= demand`, после загрузки
  `pnputil /restart-device "ROOT\ELISHNT\0000"` (UBR читается только когда реестр готов).
- qcpep 319e01e9 (патч LPI), UEFI-образ lpiS3-u1 (`fastboot boot`, boot_b не прошит).
- Откат elishnt: work\dev\pack1\elishnt-rollback.ps1 (на планшете C:\elish\nt\).

## Следующие шаги (по убыванию пользы)
1. Выяснить, вызывается ли путь LPI_PRE_EXECUTE (qcpep+0x80750 / 0x15DB0) при глубоком сне и почему ядро не
   выбирает платформенное состояние (агент lpi-why, work\deepseek\*-lpi-why.answer.md).
2. Бисекция потребителей (по одному за 4–5 мин сна на батарее, кабели вынуты): Wi-Fi QCA6390
   (PCI\VEN_17CB&DEV_1101…), ADSP (ACPI\QCOM251D\0), ключи qcpep `HWDRIPS`, USB, тач, дисплейный floor.
   Карта потребителей: work\deepseek\20261107-004130-g-consumers.answer.md.
3. Постоянное решение для Bluetooth (чтобы BT работал, а UR18 уходил в F1): DoNotEnterD3 у qcbtfmuart —
   читается из `Control\Class\{e0cbf06c-…}\<NNNN>\Parameters` (не из Services\QcBluetooth); разбор —
   work\deepseek\*-bt-idle.answer.md. Не проверялось на планшете.
4. Звук: AFE/TDM 12,288 МГц и 7 усилителей работают в сне круглосуточно; нет PoFx/Dx у elishwav/elishaud
   (аудит work\deepseek\*-audio-audit.answer.md). После DRIPS.

## Процедуры (грабли дня)
- Отладочная загрузка: `bootsequence` (work\dev\pack1\seq-only.ps1) → `shutdown /r /t 0` по ssh → планшет
  в fastboot (или в Android — тогда `adb -s ELISH_SERIAL reboot bootloader`) → свежий kd (убить kd и kdwrap,
  mv out.log, kdwrap.ps1, `in.txt` НЕ оставлять) → `fastboot boot …lpiS3-u1.img` → на первой остановке
  `bc *; sxd ld; sxd ud; sxd iml; g`.
- Break-in через `C:\kd\break` иногда не срабатывает (после установки elishnt — не доказано, что причина в нём).
- kd читает только RAM: `!dd [uc] <MMIO>` → «Physical memory read failed» → MMIO читать драйвером
  (elishobs/elishgpu).
- Gemini: tools\dsh-g.ps1 + tools\patch-gemini.yml (antigravity-gemini-3.8-flash), по одному запуску.
- Обёртки dsh-*.ps1 теперь UTF-8 (раньше кириллица в заданиях превращалась в «?»).

## GPU (с чистого листа)
Карта ресурсов Adreno 650 — work\deepseek\20261107-*-gpu-merge, пакет kd-проверок work\dev\gpu-clean
(для kd непригоден, адреса и gate'ы проверены), драйвер чтения MMIO по этапам work\dev\elishgpu (в доработке).
Этап A (безопасный): QFPROM speed-bin, SMMU ID, статус CX GDSC.
