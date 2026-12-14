# `elishpcie` — callers и статус вариантов

Дата: 2026-12-05

| Вариант | Статус | Caller/граница |
|---|---|---|
| `data/share/src/elishpcie` | historical-base | старый WSL build contract; текущих активных callers не найдено |
| `data/xe/elish-windows/drivers/elishpcie` | historical-copy | побайтная копия base, собственного active caller не найдено |
| `work/dev/elishpcie-gpio20` | active-local-evidence | `pack1/pack-push.ps1` и `pack1/pack-install.ps1` потребляют GPIO20 signed artifact |
| `release/drivers/elishpcie` | release-derived | побайтный экспорт GPIO20-ветки, но без собственного build entrypoint |

Доказанное содержимое: base и GPIO20 различаются по `elishpcie.c`, а
`work/dev/elishpcie-gpio20/src/elishpcie.c` совпадает с
`release/drivers/elishpcie/elishpcie.c`. Поэтому эти каталоги нельзя объединять
как семантически одинаковые дубликаты.

Machine-readable классификация — `ELISHPCIE-CALLERS.json`; gate —
`verify-elishpcie-callers.ps1`. Он проверяет callers/evidence, различие base и
GPIO20 и эквивалентность GPIO20/release. Установка, подпись и устройство в
этом аудите не выполняются.

## Вывод

Текущая безопасная граница: GPIO20 — активный локальный candidate и источник
release export; base — historical source. Следующая возможная миграция — только
создание единого unsigned build entrypoint для GPIO20 с отдельным решением о
том, будет ли `release/` производным output или станет canonical source.
