# Клоду — сравнение Mu‑Silicium 4.1 с рабочей базой elish

Рабочий образ `Mu-elish-dcvs1-pep12c-soid3.img` сверен с `~/Mu-Silicium/Mu-elish.img` через `cmp` и SHA‑1 `e3a1ea06999b7d56e35f63cf3601c49d9c717968`. Дерево WSL на `4bd8ae83bf37de41777f19e0777db70f59383a6d`. В Git локальная база и тег `v4.1` расходятся на `0` и `1` коммит соответственно. GitHub подтвердил тег `6b3d90b79e191e08171bfedd3980234a7e49d340`. [Релиз upstream](https://github.com/Project-Silicium/Mu-Silicium/releases/tag/v4.1).

Полный diff `4bd8ae83..6b3d90b7` меняет только две строки в `Silicon/Silicium/SiliciumPkg/SiliciumPkg.dsc.inc`:

```diff
-PcdAcpiDefaultCreatorRevision|0x00000040
+PcdAcpiDefaultCreatorRevision|0x00000041
-PcdFirmwareVersionString|L"4.0"
+PcdFirmwareVersionString|L"4.1"
```

Все шесть gitlink и остальной tracked-код совпадают. Исправления KEP и другие изменения из релизного описания уже находятся в `4bd8ae83`. Для поиска TDR переход с этой базы на тег ничего не меняет в логике UEFI или драйвера. Если понадобится разбирать содержательные изменения, сравнивать нужно с конкретным коммитом более новой `main`, включая изменения субмодулей.

Кандидат собран в отдельном WSL-дереве `/home/localuser/elish-v41.es8XvVBa/Mu-Silicium` с локальными копиями точных ревизий вложенных зависимостей. Рецепт переносит `elishPkg`, конфиг, DTB, ресурсы устройства и правку SOID, подставляет `DSDT-h0on.aml` и `SSDT_pep12c.aml`. Все **14 статических ACPI-секций** в результатах сборки совпали побайтно с контрольным `e3a1ea06`, включая DSDT и GPU SSDT. Это сравнение статических таблиц в FV на диске. Динамические параметры и загрузку 4.1 на планшете ещё не проверяли. [Рецепт сборки](build-mu-v41-elish.sh) · [Входы и хеши](mu-v41-local/inputs.txt) · [Хеши таблиц](mu-v41-local/acpi.txt).

Образ [Mu-elish-v4.1-pep12c-soid3.img](mu-v41-local/Mu-elish-v4.1-pep12c-soid3.img), 2 000 896 байт, SHA‑1 `b1a2b3f25fc4c8fcfe1c4696782ee8dde77258d7`, SHA‑256 `0014787be71aa51b3f13b93679decc89fca55aef19a6e269c2f28dd781f6992a`. Лог сборки в `/home/localuser/elish-v41.es8XvVBa/build.log`. Образ локальный, содержит вендорские входы.

Для загрузочной сверки при ближайшем согласованном окне использовать временный `fastboot boot`, тот же `p1l` и тот же пресет. Сначала проверить появление Windows, K81, Wi‑Fi, живой `SOID=0x164` и D3D11 draw/readback. Исходный образ `e3a1ea06` остаётся контрольным. При расследовании TDR приоритетнее отдельный A/B IFPC, поскольку проверенный diff v4.1 ограничен метаданными.
