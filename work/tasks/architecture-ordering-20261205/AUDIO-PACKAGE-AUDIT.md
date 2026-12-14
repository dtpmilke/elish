# WaveRT `elishwav` — аудит package/config contract

Дата: 2026-12-05

Машинный contract source: `WAVE-RT-CONTRACT.json`. Он фиксирует unresolved
status, кодовые defaults, документированный рабочий профиль и роли, из которых
`audit-audio-package.ps1` получает candidate/package/consumer paths через
`SOURCE-REGISTRY.json`; это не deployment или signing manifest.
Decision packet в том же contract содержит два профиля (`documented-working`
и `code-default`), оба `unapproved`, и четыре acceptance conditions; он
структурирует product choice, но не выбирает его и не изменяет package.

## Доказательства

| Объект | Наблюдение |
|---|---|
| Канонический рабочий кандидат | `work/dev/d5-audio/p3c/src/dsp.h` и `plat.c` |
| Кодовые defaults | `DspEnable=0`, `DspMask=0xFF`, `DspLife=1` (`dsp.h:245-263`) |
| Проверенный рабочий режим | `DspEnable=1`, `DspMask=4`, `DspLife=1` (зафиксирован в `docs/AUDIO-BRINGUP-2026-11-15.md` и `p3c/REPORT.md`) |
| Основной INF-источник | `data/xe/elish-audio/inf/elishwav.inx` |
| Пакет v1 | `data/share/pkg-elishwav/pkg/elishwav.inf` |
| Пакет v2 | `data/share/pkg-elishwav-v2/pkg/elishwav.inf` |

Поиск `DspEnable`, `DspMask`, `DspLife` в `.inx`, v1 INF и v2 INF не дал
совпадений. INF действительно устанавливает устройство, службы, endpoint и
интерфейсы, но не задаёт Device Parameters, от которых зависит включение DSP,
маска усилителей и жизненный цикл DSP.

`work/dev/pack1/pack-install.ps1` является зарегистрированным consumer и
явно выставляет `DspLife=0`, что конфликтует с p3c code default `DspLife=1`.
Audit теперь показывает этот конфликт отдельно; он не является основанием
самостоятельно выбирать новый install profile.

Хеши проверенных текстовых входов:

- `elishwav.inx`: `ADB6D2D1C0E520889FD03D90B13C0F05BADFCA14F6342149136C5DC48E353B47`;
- v1 `elishwav.inf`: `CA3BAE1AC91761AAF91F69C590F04AF26A9466BE4A25AAC6ABA99D736A82D9D9`;
- v2 `elishwav.inf`: `A89A36EB01B4BD9EDCD786246D0F8B6170B410DB75AE7C4D1CF719B64B6D13FE`;
- p3c `dsp.h`: `3D9A66C12DF735BD237F0B574CF8C19868752E6C62B640DD60BD56D655F823C9`.

## Архитектурный вывод

Сейчас это две точки истины: поведение задаётся p3c и ручной/внешней настройкой
реестра, а установка из чистого INF не воспроизводит проверенный режим. Это не
основание автоматически менять INF: выбор того, должен ли рабочий режим быть
безопасным default или явным диагностическим profile, является продуктовым
решением и влияет на signed package.

До такого решения публичный WaveRT-контур нельзя объявлять воспроизводимым.
Аудит оставляет код и пакеты без изменений и добавляет офлайн-проверку, которая
будет явно показывать `INCOMPLETE`, пока контракт не замкнут.

## Следующий безопасный шаг

Выбрать один контракт установки, затем добавить соответствующие `AddReg` в
единственный package source, пересобрать INF/CAT только в отдельном offline
срезе и проверить, что установленный профиль совпадает с кодом и отчётом p3c.
