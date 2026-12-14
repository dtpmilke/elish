# Retention candidate: независимая приёмка готового unsigned, 18.11.2026

**ACCEPT_UNSIGNED_ARTIFACT_OFFLINE** для SHA256 `3c010c9c48591a48c682d1e8101ef82c9cba2b989c04b5ede4211b7c897e5942` (SHA1 `f6298f69d22c4d7a43881b1e98c4a3bf02ffa334`). Это приёмка конкретного файла по ранее рассмотренному дизайну, не аппаратный результат и не доказанное исправление HFI.

Входы: исходный p1x unsigned SHA256 `9a261773186e662603fb1478be184de0dee5418571c00edf02a55b2f9a6020ce` и `retention-candidate/qcdxkm8250.unsigned.sys`. Оба прочитаны непосредственно; builder и его функции не импортировались. Скрипт `verify_artifact.py` имеет собственные PE-header parser/RVA mapper и checksum algorithm. Capstone используется дополнительно к прямому bit decode branch/register operands.

Воспроизведение:

```text
python work/tasks/gmu-fwt1-20261117/retention-review/verify_artifact.py
```

Вывод сохранён в `artifact-verification.json`.

## Проверено

- Длина файла сохранена, Machine=AA64, optional magic=PE32+, certificate directory=(0,0): кандидат unsigned. PE section table и все параметры mapping совпадают с p1x.
- Изменены **ровно три рассмотренных слова и CheckSum**, никаких других байтов. Физический diff —8 байт: branch2байта, literal3байта, store1байт, checksum2байта. Это не означает, что все12 байт трёх слов обязаны отличаться.
- RVA2bc6d0/file2286d0: `81000054`→`04000014`, B.NE→B. Отдельное bit decoding обоих branch даёт один target2bc6e0; Capstone подтверждает `b #0x2bc6e0`.
- RVA22360/file20960: lowDWORD `00e10300`→`30e70100`. Полный QWORD теперь1e730, upperDWORD0 сохранён. Альтернативный QWORD22358 также1e730 и не изменён. Поэтому оба рассмотренных stop selectors выбирают один A650 offset.
- RVA22000/file20600: `3f6928b8`→`386928b8`: изменено только Rt31→24. Прочие encoding bits одинаковы, Rm=8, Rn=9; Capstone `str w24,[x9,x8]`. Размер/тип32-битной store и адресное вычисление сохранены. W24=1 в21e50 сохранён; его доминирование/ABI-условие рассмотрены отдельно в REPORT.md.
- Start state.bit0 gate2bc6bc..2bc6c0, stop state/model selectors21fb4..21ffc и остальные start/stop инструкции побайтно сохранены, кроме перечисленных слов. Новых ветвей, caves, кода в firmware или logger не добавлено.
- Embedded GMU slot RVA171790/file16fb90 ёмкостью32ed*4 побайтно совпадает с p1x. Более сильная полная diff-проверка показывает, что все прочие встроенные payload вне трёх host sites также неизменны.
- PE CheckSum по независимому16-bit fold алгоритму равен002c5cea и совпадает с записанным полем file150.

## Границы приёмки

Дизайн принят для контролируемого elish/A650 эксперимента с фактическими selectors model5002b2/family71. Store22000 общий для моделей; не переносить файл как универсальное исправление устройств. S/R start.bit0 gate сохранён: поддержание GENERAL_7=1 предполагает, что используемый CX path не обнуляет регистр вне I/P. Точное тождество KGSL coldboot state machine, runtime readback MMIO, отсутствие HFI/render/SMMU/панельных регрессий этим файлом не доказаны.

Ничего не подписывалось, не устанавливалось и не отправлялось устройству/KD. Подпись и любые аппаратные действия остаются отдельным этапом координатора.
