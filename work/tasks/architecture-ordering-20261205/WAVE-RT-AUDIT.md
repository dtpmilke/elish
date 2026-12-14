# WaveRT `elishwav` — карта источников и вариантов

Дата: 2026-12-05. Офлайн-анализ файлов, хешей и сборочных отчётов; устройство,
подпись и деплой в этом раунде не выполнялись.

## Роли каталогов

| Каталог | Роль | Доказательство |
|---|---|---|
| `data/share/src/elishwav/` | базовый WaveRT/PortCls источник | базовые `dsp.h`, `plat.c`, `build.sh` |
| `data/share/src/elishwav-dsp/` | ранний DSP-вариант | `dsp.h`/`plat.c` отличаются; отдельный старый `.sys` |
| `data/share/src/elishwav.pre-dsp/` | до-DSP историческая ветка | отсутствуют DSP-файлы и другая сборка |
| `data/share/src/elishwav.bak-42270d52/` | резервный снапшот | часть файлов совпадает с базой, документация/`dsp.h`/`plat.c` отличаются |
| `work/dev/d5-audio/src/` | рабочая копия базового источника | ключевые исходники совпадают с `data/share/src/elishwav` |
| `work/dev/d5-audio/p3b/src/` | промежуточная DSP-ветка | отдельные изменения `dsp.h` и `plat.c` |
| `work/dev/d5-audio/p3c/src/` | текущий рабочий кандидат | p3c исправляет p3b и имеет проверенный unsigned output |
| `release/` | публичного WaveRT-среза нет | отдельного `release/audio` или `release/drivers/elishwav` не найдено |

`data/xe/elish-windows/README.md` упоминает `elishwav` как будущий перенос в
дерево drivers, но каталога `data/xe/elish-windows/drivers/elishwav` в текущем
срезе нет. Это расхождение документации и файловой границы.

## Хеши ключевых файлов

| Файл | База | `elishwav-dsp` | p3c |
|---|---|---|---|
| `dsp.h` | `ABB4076C49BF8D2BF968EE7466C4280F33041F0024A786C17737A230F2DD8F35` | `DFE413CA3CFB76EA693144CC8E44DD78AB10423CC41C2710BEC101FFB42F538D` | `3D9A66C12DF735BD237F0B574CF8C19868752E6C62B640DD60BD56D655F823C9` |
| `plat.c` | `2C7FB64EC6AD314F8AE11B2D03D778524CE134F1BEC0A65EFDCCAA8A0D02471D` | `836C2A0808F4341EB1FA6415D6E901AD3EEEB29D714FB91E4524679906CF2765` | `17641242F5BFF5BCF2408E1BA52D423BEB80B22AC3DDA26CA7128629825F8B96` |
| `build.sh` | `CF714A8CB9A395539F7E302221E0CF79973393FD4525019F4D445B1E806752D0` | совпадает с базой | `160D047CECE2B0985FC9313C8DC5C28D8729C8C29C097219CCCB9687CC87FA2F` |

В p3c общие `adapter.cpp`, `minwave.cpp`, `mintopo.cpp`, `common.h`, `fwblob.h`,
`cs35l41_fw.c/.h`, `cs35l41_dsp_seq.h`, `smmu.h` и другие платформенные файлы
совпадают с базовой рабочей копией. Изменения локализованы в DSP-логике и её
жизненном цикле, а не размазаны по всему драйверу.

## p3b → p3c

Независимая статистика diff:

- `dsp.h`: 48 добавлений, 6 удалений;
- `plat.c`: 10 добавлений, 1 удаление.

Отчёт p3c описывает пять исправлений: порядок `DspPlayOn`/громкости, защита от
повторного stop, `DspQuickOff` для мёртвого DSP, диагностика ошибок `AMP_EN`/
`GLOBAL_EN` и сохранение пути `DspLife=0` без изменений.

## Артефакты и доказанный статус

- p3c unsigned: `work/dev/d5-audio/p3c/out/elishwav-p3c.unsigned.sys`, SHA-1
  `9CD32A85B0D6542A3125C7D920B0580AB2523BA4`, SHA-256
  `65AC55D3A0B12D79CAB2AFC3A90DE3795E5D48DA778D38B1D5660513C74C5A7A`.
- p3c signed evidence: `work/dev/signed/elishwav-p3c.sys`, SHA-1
  `00AD4BB9A297C980647BF8F506FF065777773913`, SHA-256
  `48AB8545C014E31914976C013B3785CE5CF01054614778CCE6D7F4738142B172`.
- `docs/MODULES-2026-11-15.md` называет p3c текущим рабочим WaveRT-кандидатом и
  отдельно предупреждает, что чистая установка не задаёт проверенные `Dsp*`
  параметры в INF.
- Отдельный аудит `AUDIO-PACKAGE-AUDIT.md` подтвердил это по текущим файлам:
  `.inx`, v1 INF и v2 INF не содержат `DspEnable`, `DspMask` или `DspLife`, тогда
  как p3c читает defaults `0/0xFF/1`; проверенный режим `1/4/1` в чистом пакете
  не воспроизводится. Офлайн-проверка — `audit-audio-package.ps1`.

## Архитектурный вывод

Для рабочего поведения каноническим кандидатом является `p3c`, а не старый
`data/share/src/elishwav-dsp`. Но p3c пока живёт только в `work/dev`, поэтому
публичного единого источника истины нет: `data/share/src/elishwav` остаётся старой
базой, а `release/` не содержит WaveRT-кода.

Firmware boundary также не замкнут: `fwblob.h` — сгенерированный встроенный
заголовок, его генератор находится в `work/dev/d5-audio/src/tools/mkfwblob.py`, а
в публичном release-контуре этот драйвер отсутствует. Перенос требует отдельного
решения о лицензии, формате входа firmware и параметрах INF, поэтому удаление или
механический экспорт p3c сейчас преждевременны.

## Следующая партия

1. Выбрать продуктовый контракт для `DspEnable/DspMask/DspLife`; до этого пакет
   намеренно не менять.
2. Сделать публичный unsigned build entrypoint с внешним firmware input по образцу
   `release/touch`, не меняя рабочую ветку до сравнения output.
3. После решения добавить параметры в единственный package source, пересобрать
   INF/CAT в отдельном offline-срезе и перевести audit из `INCOMPLETE` в `PASS`.
