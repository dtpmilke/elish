# `nvtbb` — callers и статус entrypoint’ов

Дата: 2026-12-05

## Результат

| Контур | Статус | Фактический caller/граница |
|---|---|---|
| `data/share/src/nvtbb/build.sh` | historical-base | активных executable callers не найдено; ссылки — inventory/audit |
| `data/share/src/nvtbb-wdt/build.sh` | historical-wdt | активных executable callers не найдено; ссылки — inventory/audit |
| `data/share/src/nvtbb-wdt/build-variants.sh` | historical experiment | A/B entrypoint, не public builder |
| `work/dev/fixes/nvtbb-wdt/build-nosign.sh` | historical experiment | unsigned D0 evidence и `work/dev/fixes/REPORT.md` |
| `work/dev/nvtbb-disp/build-nosign.sh` | active local evidence | `work/dev/signed/sign2.sh` потребляет его output |
| `work/dev/nvtbb-disp/build-variants.sh` | historical experiment | A/B entrypoint, не public builder |
| `release/touch/build.py` | canonical public | public unsigned builder, описан в `release/touch/README.md` |
| `work/dev/signed/sign2.sh` + `pack1/*` | consumer, not builder | подпись/пакетирование `nvtbb-disp`, не отдельная реализация C |

Поиск проводился по `docs`, `work/tasks`, `work/dev`, `release`,
`data/share/src`, `data/xe/elish-windows`, с исключением `work/runs`, `backup`,
`secrets`. Повторяемая классификация хранится в
`NVTBB-ENTRYPOINTS.json`; gate — `verify-nvtbb-entrypoints.ps1`.

## Вывод

Для public touch нужно поддерживать `release/touch` как единственную public
границу. `work/dev/nvtbb-disp` сохраняется как active local evidence, потому что
его unsigned output имеет отдельный signing caller. Базовые/WDT/A-B сборщики
явно помечены historical и не удаляются: их файлы нужны как evidence и для
воспроизведения старых сравнений. Удаление возможно только после отдельной
проверки diff-артефактов и лицензирования firmware.
