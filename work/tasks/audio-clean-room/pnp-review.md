# PnP-ревью elish-pc (audio/DSP/codec/Qualcomm) — только свежий probe

Источник: `live.json`, Timestamp `2026-11-08T19:29:14.4164412+04:00`, Computer `REDACTED`, Build `26100`, UBR `4349`, 281 PnP node. Старые аудиоисточники, патчи и выводы не читались; никакой модификации, только чтение JSON.

## 1. Аудио-зависимые узлы

| InstanceId | FriendlyName | Class | Status | Problem |
|---|---|---|---|---|
| `ACPI\ELSH3541\0` | Звук elish (CS35L41 x8) | MEDIA | **Error** | **22** |
| `ACPI\QCOM251D\2&DABA3FF&0` | Qualcomm(R) Aqstic(TM) | System | OK | 0 |
| `ADSP\VEN_QCOM&DEV_2510&SUBSYS_MTP08250\3&2DD506EB&0&0` | AMSS_Child00 | null | **Error** | 28 |
| `ADSP\VEN_QCOM&DEV_2510&SUBSYS_MTP08250\3&2DD506EB&0&1` | AMSS_Child01 | null | **Error** | 28 |
| `ACPI\QCOM2518\12` | Qualcomm(R) UART Bus Device (COM1) | Ports | **Error** | **22** |
| `SWD\MMDEVAPI\MICROSOFTGSWAVETABLESYNTH` | Программный синтезатор звуковой таблицы Microsoft | SoftwareDevice | OK | 0 |

Code 22 = CM_PROB_DISABLED (устройство отключено). У `ELSH3541` и `QCOM2518\12` это прямой факт из JSON. Code 28 = CM_PROB_FAILED_INSTALL. У `ELSH3541` ключевой факт: драйвер присутствует, но отключён, и это единственный аудио-MEDIA-узел.

## 2. Qualcomm/DSP-зависимые узлы (Problem != 0, релевантные аудио-тракту)

| InstanceId | FriendlyName | Class | Problem |
|---|---|---|---|
| `ACPI\QCOM250A\1`, `\5`, `\6`, `\7`, `\D`, `\E`, `\F`, `\10` | null | null | 28 |
| `ACPI\QCOM2512\0`, `\1`, `\2` | null | null | 28 |
| `ACPI\QCOM2514\2&DABA3FF&0` | null | null | 28 |
| `ACPI\QCOM2513\2&DABA3FF&0` | null | null | 28 |
| `ACPI\QCOM2535\1B` | null | null | 28 |
| `ACPI\QCOX2518\D`, `\E` | null | null | 28 |
| `ACPI\VEN_QCOM&DEV_258C&SUBSYS_MTP08250&REV_0002\2&DABA3FF&0` | null | null | 28 |
| `ACPI\QCOM254C\0`, `QCOM254E\0`, `QCOM2550\0`, `QCOM255C\0`, `QCOM255C\1`, `QCOM255D\0`, `QCOM255D\1`, `QCOM255E\64`, `QCOM259D\0` | Qualcomm(R) System Manager Device | System | 31 |
| `ACPI\QCOM253A\...` (Display) | Qualcomm(R) Adreno(TM) 640 GPU | Display | 32 |

Code 31 = CM_PROB_FAILED_ADD; 32 = CM_PROB_NORMAL_CONFLICT. Остальные `Problem 28` — это незановоченные ACPI-устройства без FriendlyName, не аудио.

## 3. Службы и endpoints

- `Audiosrv` Status 4 (Running), StartType 2.
- `AudioEndpointBuilder` Status 4, StartType 2.
- `MMCSS` Status 4, StartType 2.
- Endpoints: ровно один — `{3437e6fa-b3ac-4a19-8321-d5ce73bd0191}`, Direction `Render`, DeviceState 4.

В JSON нет ни одного Capture-endpoint, хотя аудио-кодек и DSP-узлы присутствуют.

## 4. Ранжированные гипотезы (по убыванию вероятности)

1. **`ACPI\ELSH3541\0` (CS35L41 x8) отключён (Problem 22 / CM_PROB_DISABLED).** Единственный аудио-MEDIA-узел; его отключение напрямую объясняет отсутствие звука при живых Audiosrv/EndpointBuilder/MMCSS. Проверка: read-only `Get-PnpDeviceProperty` для `DEVPKEY_Device_LastArrivalDate` / `DEVPKEY_Device_InstallDate` / `DEVPKEY_Device_DriverInfPath` и `DEVPKEY_Device_Disabled` — если драйвер ставился, а устройство выключено, это причина №1.
2. **`ADSP\VEN_QCOM&DEV_2510&SUBSYS_MTP08250\3&2DD506EB&0&0` и `...&0&1` (AMSS_Child00/01) Problem 28 (CM_PROB_FAILED_INSTALL).** Незановоченные ADSP-узлы — это DSP-тракт; если он не поднят, codec/DSP-путь не поднимается даже при живом Aqstic. Проверка: наличие драйвера и почему установка не удалась (read-only `Get-PnpDeviceProperty` на `DEVPKEY_Device_DriverInfPath`, `DEVPKEY_Device_ProblemStatus`, `DEVPKEY_Device_InstallDate`).
3. **`ACPI\QCOM2518\12` (Qualcomm UART Bus Device, COM1) Problem 22.** Тот же code 22, что и у `ELSH3541`; в этой же сессии уже использовался для аудио-связанного UART/отладочного канала. Если отключён UART — отключён и соседний audio-узел тем же паттерном. Проверка: `Get-PnpDeviceProperty` `DEVPKEY_Device_Disabled`, `DEVPKEY_Device_DriverInfPath`.

## 5. Минимальный следующий read-only probe

Один read-only проход, только `Get-PnpDeviceProperty` (без `Enable-PnpDevice`, без `Disable-PnpDevice`), по точным InstanceId из раздела 1:

```powershell
$ids = @(
  'ACPI\ELSH3541\0',
  'ACPI\QCOM251D\2&DABA3FF&0',
  'ADSP\VEN_QCOM&DEV_2510&SUBSYS_MTP08250\3&2DD506EB&0&0',
  'ADSP\VEN_QCOM&DEV_2510&SUBSYS_MTP08250\3&2DD506EB&0&1',
  'ACPI\QCOM2518\12'
)
foreach ($id in $ids) {
  $d = Get-PnpDeviceProperty -InstanceId $id -ErrorAction SilentlyContinue
  $d | Where-Object { $_.KeyName -match 'Disabled|DriverInfPath|ProblemStatus|InstallDate|LastArrivalDate|DriverDesc|DriverVersion' } |
    Select-Object KeyName, Data
}
```

Дополнительно (read-only, без изменения): `Get-PnpDevice -Class MEDIA,AudioEndpointProcessingObject -Status Error | Format-List InstanceId,FriendlyName,Status,Problem` — чтобы убедиться, что `ELSH3541` единственный аудио-ошибочный узел. Никаких изменений устройств, только свойства.

## 6. Ограничения

- Расшифровка кодов (22=CM_PROB_DISABLED, 28=CM_PROB_FAILED_INSTALL, 31=CM_PROB_FAILED_ADD, 32=CM_PROB_NORMAL_CONFLICT) — стандартное соответствие CM Problem codes, а не поле JSON. В JSON есть только числовые `Problem`/`Status`; формулировки «отключён», «не зановочено», «конфликт» — интерпретация, а не прямые данные.
- Старые выводы, патчи и планшет не читались; отчёт опирается только на перечисленные InstanceId и их Problem/Status.
