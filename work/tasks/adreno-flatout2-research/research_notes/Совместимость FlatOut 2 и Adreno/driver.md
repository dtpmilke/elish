# QCDX на Snapdragon 870 / elish: драйвер и графические пути FlatOut 2

## 1. Что известно о версии 27.20.2140.0 и ветках WoA?

### Takeaway
Публичный `qcdx8250.inf` действительно содержит `27.20.2140.0000` (то же числовое значение, что `.0`). Это ближайший эталон для сравнения с elish, но не доказательство происхождения или совместимости локального `qcdxkm8250-p2j.sys`. Номер версии сам по себе не различает 8250 и 8180.

### Cited Findings
- WOA-Project называет Kona BSP пакетом для официальных референсных устройств Snapdragon 865 (MTP), перечисляет 865 и 870, но оставляет перечень работающих функций неопределённым. Отдельно автор Linux DTS связывает Xiaomi Mi Pad 5 Pro (`xiaomi,elish`) с `qcom,sm8250`; это свидетельство о плате/семействе, не о поддержке Windows. [Kona BSP README, фиксированный коммит](https://github.com/WOA-Project/windows_silicon_qcom_kona/blob/22221a09e02cb7054792427af60299b1c34d3c3e/README.md) · [Патч DTS автора порта](https://lists.openwall.net/linux-kernel/2023/01/25/450).
- Kona: `DriverVer = 10/30/2024, 27.20.2140.0000`, каталог `qcdx8250.cat`, KMD `qcdxkm8250.sys`, модели NTARM64 с `ACPI\VEN_QCOM&DEV_253A` и, среди прочих, `SUBSYS_MTP08250`. Обычный INF содержит отдельные D3D11/D3D12 `UserModeDriverNameWow` (линейки `...x86um8250` / `...x86umrs38250`), ARM64/ARM64X и отдельные CHPE-файлы с записями переименования при копировании. Публичный FFU INF имеет тот же `DriverVer`, но свой каталог и другую конфигурацию UMD. Значит, имя файла в дереве не равно доказательству, какой PE фактически загрузился. Строка `QC_Device` в INF — **Adreno 640**, не достоверная идентификация физического GPU. [Обычный INF](https://github.com/WOA-Project/windows_silicon_qcom_kona/blob/22221a09e02cb7054792427af60299b1c34d3c3e/Drivers/Graphics/DXKM/qcdx8250.inf) · [FFU INF](https://github.com/WOA-Project/windows_silicon_qcom_kona/blob/22221a09e02cb7054792427af60299b1c34d3c3e/Drivers/Graphics/DXKM/qcdx_ffu8250.inf) · [дерево DXKM](https://github.com/WOA-Project/windows_silicon_qcom_kona/tree/22221a09e02cb7054792427af60299b1c34d3c3e/Drivers/Graphics/DXKM).
- Microsoft перечисляет `27.20.2140.0000` (4 марта 2025) и `27.20.2160.0000` (13 ноября 2025, Wi-Fi) для **Surface Pro X / Adreno 680**; зеркало относит их к `qcdx8180.cab`, а 8180 — к семейству 8cx/SQ, не SM8250. Даты выпусков на Surface не равны дате `DriverVer` в INF. Соседние ветки 7180/7280 (7c), 8280 (8cx Gen 3/SQ3), 8380/8480 (X/X2) годятся как справочные, а не как кандидаты для elish. Зеркало прямо предупреждает о наличии пакетов Windows Update из flight-групп; Qualcomm ограничивает свой современный универсальный драйвер платформой Snapdragon X/X2. [Microsoft Surface Pro X update history](https://support.microsoft.com/en-us/surface/updates/surface-pro-x-update-history) · [8180_CAS changelog](https://github.com/WOA-Project/Qualcomm-Reference-Drivers/blob/master/Surface/8180_CAS/CHANGELOG.md) · [карта веток зеркала](https://github.com/WOA-Project/Qualcomm-Reference-Drivers) · [официальный каталог Qualcomm X](https://softwarecenter.qualcomm.com/catalog/item/Windows_Graphics_Driver?osArch=ARM64&osType=Windows&version=2026.08.3).

### Inferences
- Сравнивать локальный комплект следует с целым Kona DXKM, не с одним бинарником и не с Surface по номеру. Другая ветка, даже с более новым номером, не подтверждает ни совместимость KMD/UMD/firmware, ни исправление для FlatOut 2.

### Gaps
- Нет публичного подтверждения, что `qcdxkm8250-p2j.sys` идентичен либо произведён именно из этого снимка Kona; статус test-signed дан координатором. Не найден публичный релиз или changelog обновлённого 8250 DXKM с подтверждённым исправлением x86 FlatOut 2 на elish. История публичного `qcdx8250.inf` показывает [Kona v2412 checkpoint](https://github.com/WOA-Project/windows_silicon_qcom_kona/commit/d72a863fed845ffa1db8bf70a2f411108d92c047), но это не исчерпывает закрытых веток.

## 2. Что говорят успешные x86-пробы и сбой dgVoodoo FL11?

### Takeaway
По вводным координатора, x86 QCDX UMD загружается, простые прямой D3D11 и D3D9On12 проходят, а dgVoodoo FL11 нет. Это сужает область поиска, но не доказывает общий дефект FL11, повреждение QCDX или ошибку конкретного компонента.

### Cited Findings
- WoA эмулирует x86 пользовательский код; компоненты ядра должны оставаться ARM64. Microsoft D3D9On12 — `d3d9on12.dll`, реализация D3D9 DDI поверх D3D12, а не замена API `d3d9.dll` и не проверка того же вызова/маршрута, что у dgVoodoo → D3D11. Наличие x86-вариантов в Kona не исключает выбора CHPE или программного адаптера в конкретном тесте. [Microsoft WoA emulation](https://learn.microsoft.com/en-us/windows/arm/apps-on-arm-x86-emulation) · [Microsoft D3D9On12](https://github.com/microsoft/D3D9On12) · [Kona INF](https://github.com/WOA-Project/windows_silicon_qcom_kona/blob/22221a09e02cb7054792427af60299b1c34d3c3e/Drivers/Graphics/DXKM/qcdx8250.inf).
- Автор dgVoodoo документирует выход D3D11/D3D12, разные FL и WARP; v2.85 добавляет CHPE для эмулируемых x86-процессов, а v2.86.3 делает D3D12 выходом по умолчанию на Arm (включая эмулируемые x86/x64), с общей оговоркой о работе D3D11-драйверов. Это первичное свидетельство о предосторожности на Arm, **не** подтверждение сбоя SM8250/27.20.2140.0. В release notes D3D12 FL11 тоже фигурирует, поэтому одного ярлыка «FL11» недостаточно для определения API. [Описание Dege](https://dege.freeweb.hu/dgVoodoo2) · [v2.85](https://github.com/dege-diosg/dgVoodoo2/releases/tag/v2.85) · [v2.86.3](https://github.com/dege-diosg/dgVoodoo2/releases/tag/v2.86.3) · [история релизов](https://github.com/dege-diosg/dgVoodoo2/releases).

### Inferences
- Если в прямой пробе зафиксированы аппаратный адаптер и реально возвращённый `11_0`, результат исключает только универсальную неспособность создать такой D3D11 device в тех условиях. Успешное создание устройства не покрывает формат, шейдер, MSAA, swap chain, Present и последовательность состояний, которыми пользуется обёртка. [Microsoft D3D11CreateDevice](https://learn.microsoft.com/en-us/windows/win32/api/d3d11/nf-d3d11-d3d11createdevice) · [дополнительные возможности D3D11](https://learn.microsoft.com/en-us/windows/win32/direct3d11/using-direct3d-optional-features-to-supplement-direct3d-feature-levels).
- Загрузка UMD и простой успешный прогон не исключают ошибок конкретного пути QCDX, dgVoodoo, эмуляции, DXGI/presentation или взаимодействия между ними. D3D9On12 pass не означает, что FlatOut 2 без обёртки использует D3D9On12 автоматически.

### Gaps
- Нет публичного воспроизводимого отчёта об этой комбинации и нет в предоставленном контексте точного первого сбойного API, HRESULT/exception, LUID/фактического FL, режима вывода, версии или PE-варианта dgVoodoo. Отдельные отчёты о других Adreno не локализуют этот сбой.

## 3. Как отделить проверяемое от гипотез офлайн?

### Takeaway
Сначала установить идентичность файлов и фактический путь успешной/неуспешной пробы из уже сохранённых артефактов. Если данных недостаточно, оставить причину открытой: статическое сравнение не проверяет поведение Adreno.

### Cited Findings
- Сопоставление драйвера требует совпадения Hardware ID или Compatible ID в применимой секции INF; `DriverVer` сам по себе это не заменяет. Для x86/CHPE/ARM64X недостаточно имени файла; есть PE-заголовки, load-config и таблицы импортов/экспортов. [Microsoft: как Windows выбирает пакет](https://learn.microsoft.com/en-us/windows-hardware/drivers/install/how-windows-selects-a-driver-for-a-device) · [PE format](https://learn.microsoft.com/en-us/windows/win32/debug/pe-format) · [ARM64X PE](https://learn.microsoft.com/en-us/windows/arm/arm64x-pe).

### Inferences
1. По локальным копиям/снимкам (только чтение) построить манифест: источник и commit/пакет, INF `DriverVer`, применимая секция и модели Hardware ID, имя CAT как метаданные, `CopyFiles`/rename, `UserModeDriverName*`, SHA‑256 и version resource каждого KMD/UMD/компилятора и GPU firmware. Отдельно сравнить PE machine, CHPE/ARM64X load-config, imports/exports. Учитывать, что разные хеши KMD могут отражать контейнер подписи или изменение кода; по одному хешу причину не определить. Не читать ключи и не выполнять действия с подписью.
2. По сохранённым журналам/дампам свести для каждой пробы OS build, x86/CHPE-вариант, пути и хеши загруженных модулей, локальный/системный `d3d9.dll`, наличие `d3d9on12.dll` и D3D12 в соответствующем пути, адаптер/LUID и software flag, API вывода и запрошенный/возвращённый FL, последний успешный и первый сбойный вызов с HRESULT. Разделить этапы adapter/device → ресурсы и шейдеры → swap chain → Draw/Present. Само присутствие DLL не доказывает, что её путь обслуживал конкретное устройство.
3. Если есть стенд без планшета, повторять только прикладную часть под контролируемым WARP или другим доступным адаптером: один и тот же x86 тест и ресурсы отдельно для прямого D3D11, явного D3D9On12 и dgVoodoo с явно указанным API/FL, без подмены системных DLL. Сбой на контроле ослабит гипотезу «только Adreno»; успех на контроле не докажет дефект QCDX. Не ставить и не смешивать пакеты; не обращаться к планшету, SSH, KD, загрузке/BCD или разделам.

### Gaps
- Без сохранённых свидетельств невозможно офлайн подтвердить фактический выбор DLL на elish, исправность железного FL11 для сценария, либо ответить, изменит ли другой пакет результат. Пробелы фиксировать без обновления устройства.
