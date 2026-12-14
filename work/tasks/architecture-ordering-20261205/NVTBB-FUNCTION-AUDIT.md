# `nvtbb` — функциональная цепочка вариантов

Дата: 2026-12-05. Анализ исходников и сборщиков, без устройства и без подписи.

## Проверенные преобразования

| Сравнение | Статистика diff | Что доказано |
|---|---:|---|
| `data/share/src/nvtbb/nvtbb.c` → `work/dev/nvtbb-disp/nvtbb.c` | 470 добавлений / 7 удалений | display-ветка существенно расширяет базовый драйвер |
| `data/share/src/nvtbb-wdt/nvtbb.c` → `work/dev/nvtbb-disp/nvtbb.c` | 245 добавлений / 19 удалений | `nvtbb-disp` построен поверх WDT/D0-линии, а не напрямую поверх базовой копии |
| `work/dev/nvtbb-disp/nvtbb.c` ↔ `release/touch/nvtbb.c` | SHA-256 совпадает | релиз экспортирует именно рабочую display-ветку |

Хеши текущего среза:

- базовый `nvtbb.c`: `38750785F8CFD6AD8D6A7C3F071F4B1B01B79487939008FFA15E28CCD26B79EE`;
- WDT `nvtbb.c`: `81532001C22C2E637A17A1E8F9F15EFB03C6706FFE40496FC18CB3E4A516EE6B`;
- display `nvtbb.c`: `641B2F0C02119174A1A11874651D67437CC06C6DBD0A4A40DF6B10B372C0CEDB`.

## Семантические слои

1. **База.** `data/share/src/nvtbb/nvtbb.c` содержит основной KMDF/HID путь,
   встроенную загрузку firmware и обычный polling. В его `build.sh` переменная
   `$NVT_DEFS` позволяет выбирать compile-time вариант; сборщик также содержит
   тестовую подпись.
2. **WDT/D0.** `data/share/src/nvtbb-wdt/nvtbb.c` добавляет варианты
   `NVT_FIX_ATOMIC`, `NVT_FIX_IDLEPOLL` и `NVT_FIX_D0`: защита SPI-транзакций,
   редкий idle polling и парковка polling-потока на D0Exit. Рядом сохранён
   `nvtbb.orig.c`, побайтно совпадающий с базовым исходником.
3. **Display.** `work/dev/nvtbb-disp/nvtbb.c` поверх WDT/D0 добавляет
   `NVT_FIX_DISP`: `PoRegisterPowerSettingCallback`, состояние `D0Active/DispOn`,
   общий `NvtGateSet` и безопасное снятие callback перед остановкой потока.
   Ключевые участки зафиксированы в `work/dev/nvtbb-disp/REPORT.md:30-40` и
   `:90-120`.

## Сборочные контракты

- Базовый `data/share/src/nvtbb/build.sh` компилирует `nvtbb.c`/`stubs.c` с
  `$NVT_DEFS`, затем подписывает результат.
- `work/dev/nvtbb-disp/build-nosign.sh` задаёт по умолчанию
  `-DNVT_RELEASE -DNVT_FIX_D0 -DNVT_FIX_DISP` и намеренно выдаёт unsigned-файл.
- `release/touch/build.py` повторяет те же три определения, генерирует `fwz.h`
  из внешнего firmware input и выдаёт unsigned-артефакт в новом output-каталоге.

Следовательно, compile-time flags — часть контракта сборки, а не случайные
локальные параметры. Потеря одного из них меняет поведение без изменения C-файла.

## Исполняемые входы, найденные офлайн

| Вход | Класс | Входной исходник / эффект |
|---|---|---|
| `data/share/src/nvtbb/build.sh` | базовая сборка + тестовая подпись | локальный `nvtbb.c`, `$NVT_DEFS` |
| `data/share/src/nvtbb-wdt/build.sh` | WDT-сборка + тестовая подпись | локальный WDT `nvtbb.c` |
| `data/share/src/nvtbb-wdt/build-variants.sh` | A/B эксперимент | `NVT_FIX_ATOMIC` / `NVT_FIX_IDLEPOLL` |
| `work/dev/fixes/nvtbb-wdt/build-nosign.sh` | исторический unsigned D0-срез | `work/dev/fixes/nvtbb-wdt/nvtbb.c` |
| `work/dev/nvtbb-disp/build-nosign.sh` | текущий unsigned display-срез | `NVT_RELEASE + NVT_FIX_D0 + NVT_FIX_DISP` |
| `work/dev/nvtbb-disp/build-variants.sh` | исторические A/B варианты | тестовые WDT flags |
| `release/touch/build.py` | публичная unsigned-сборка | `release/touch/nvtbb.c`, внешний firmware input |
| `work/dev/signed/sign2.sh` / `pack1/*` | подпись/пакетирование | внешние артефакты, не сборка исходника |

Исторические документы и diff-файлы также ссылаются на WDT-копии, но не являются
исполняемыми входами. Это различие нужно сохранить при будущей миграции ссылок.

Caller-сверка вынесена в `NVTBB-CALLERS-AUDIT.md` и
`NVTBB-ENTRYPOINTS.json`: public builder один (`release/touch/build.py`),
локальный unsigned builder `work/dev/nvtbb-disp/build-nosign.sh` имеет реального
consumer `work/dev/signed/sign2.sh`, а базовые/WDT/A-B entrypoint’ы явно
помечены historical. `verify-nvtbb-entrypoints.ps1` подтверждает 8 групп и
эквивалентность `work/dev/nvtbb-disp/nvtbb.c` ↔ `release/touch/nvtbb.c`.

## Архитектурный вывод

Для публичного touch-среза уже есть одна сильная каноническая реализация:
`release/touch/nvtbb.c` (экспорт из `work/dev/nvtbb-disp`) плюс
`release/touch/build.py` и `release/touch/mkfwz.py`. Базовые и WDT-каталоги — это
история/исходные точки миграции, а не равноправные реализации публичного touch.

Однако автоматически перемещать или удалять их нельзя: на них ссылаются старые
планы, тестовые сборщики и diff-артефакты. Нужна завершённая миграция ссылок на
канонический релизный контур с сохранением исторического evidence-класса.

## Следующая миграционная партия

1. Найти все исполняемые сборочные входы, которые ещё выбирают базовый/WDT
   `nvtbb.c`, отделив исторические документы и diff-артефакты.
2. Перевести один независимый офлайн-сборщик на `release/touch/build.py` или явно
   пометить его как historical.
3. Повторно запустить реестр и сравнить unsigned output/hash до рассмотрения
   удаления копии.
