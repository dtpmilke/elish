# Результат офлайн-среза

## Проверка после аудита Arendt

- validate-all.ps1: PASS. Тест PnP прошёл Add, отказ discovery, неверный
  chip ID, нехватку ресурсов, rollback enable, Stop/restart и Remove.
- KMD содержит A6xx и общий PnP-слой. Обе карты линковки проверены скриптом.
  Native Add выделяет контекст. Native Start запрашивает device information
  и завершается до активации. Успешный Start подтверждён в модели с моками.
- По повторному аудиту модель сохраняет активный backend до Stop/Remove,
  а KMD передаёт успешный статус модели в Windows. Отчёт в scout-driver-expert/RECHECK.md.
- Windows 11 24H2, WDDM 3.2, /GS, GsDriverEntry. InfVerif /w и /h,
  Inf2Cat и strict ApiValidator: PASS для обеих архитектур.
- ARM64 package/ElishA6xx.sys SHA-256:
  5E24697B54650D766D878DDE56D234670911CE9CBBF6C64CA12073BCD04C8A3C.
- AMD64 package-vm/ElishA6xxVm.sys SHA-256:
  CA1D31B98AD32358FD05C4EA1A1DA79E914DD9B6B104B3A372285FB15C444C6F.
- Оба пакета неподписанные. Гостевой runtime, планшет и железо не проверялись.

## История первой офлайн-сборки

Дата: 2026-12-06

## Готово

- Установлены Visual Studio Build Tools 2022 17.14.45, Windows SDK/WDK
  10.0.26100 и VC ARM64 tools.
- Подтверждены ARM64 `cl.exe`/`link.exe`, WDK `wdm.h`/`ntddk.h`, а также
  ARM64 `ntoskrnl.lib` и `displib.lib`.
- Собран и выполнен x64 regression test для A640/A650/A660/A690 profiles,
  ring bounds, wrap-around и fence invariants.
- `a6xx_hw.c` успешно скомпилирован под ARM64.
- `wddm_kmd.c` успешно скомпилирован под ARM64 с WDK headers как минимальный
  WDDM DDI-contract skeleton.
- Слинкован unsigned ARM64 PE32+ `out\ElishA6xx.unsigned.sys`; `dumpbin`
  подтвердил `AA64`, Native subsystem и entry point.
- Пакет `package\ElishA6xx.inf` прошёл `InfVerif /w`, `InfVerif /h`,
  `Inf2Cat /os:10_GE_ARM64` и `ApiValidator` как Universal.
- Единая команда `validate-all.ps1` завершилась `PASS`.
- Независимый post-fix review подтвердил отсутствие severity 1–2 findings.
- Независимый package-review повторил все проверки и подтвердил PASS.
- Read-only VM review подтвердил: Hyper-V активен, VM/switch пока нет;
  VMware/VirtualBox/QEMU не установлены.

Команда проверки:

```text
powershell -NoProfile -ExecutionPolicy Bypass -File .\tests\run-tests.ps1
```

Фактический результат:

```text
PASS: A6xx profile and ring tests
offline-test: PASS (x64 run + ARM64 core + WDDM contract compile)
```

## Ограничения

Это ещё не рабочий GPU-драйвер для установки. Сгенерированный `.sys` —
contract skeleton: отсутствуют MMIO, clocks/resets, GMU/SQE/ZAP upload,
interrupts, DMA/mapping, scheduler, power management, command submission в
железо, подпись и тест на планшете.

Точный `WindowsDriver.KernelMode.Miniport.targets` в установленном WDK не
найден; присутствуют `WindowsDriver.KernelMode.Miniport.props` и общие WDK
targets. Для текущего среза это не блокирует compile-only smoke test.

Планшет, boot/BCD, DriverStore, подпись и живой KD не затрагивались.
