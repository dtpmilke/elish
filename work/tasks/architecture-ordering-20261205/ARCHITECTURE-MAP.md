# Первичная карта архитектуры

Срез 2026-12-05. Это офлайн-инвентаризация, не доказательство текущего состояния
устройства.

## Границы рабочего пространства

| Область | Роль | Наблюдение |
|---|---|---|
| `data/share/src/` | набор собственных драйверов и их сборочных скриптов | 199 файлов; много общих файлов и исторических вариантов внутри подсистем |
| `data/xe/` | подпроекты, ACPI/UEFI/GPU, инструменты и импортированные деревья | 6493 файла; содержит и исходники, и вендорские/собранные материалы |
| `work/dev/` | эксперименты и итерации | 13214 файлов; последовательности `p1d…p2k`, отдельные ветви и выходы |
| `release/` | отдельный релизный срез | 238 файлов; отдельное вложенное Git-дерево |
| `tools/` | внешние инструменты и SDK | 5923 файла; не смешивать с продуктовым исходным кодом |
| `backup/`, `secrets/`, `work/runs/`, `archive/` | сохраняемые материалы | не являются кандидатами на уборку в этом раунде |

## Направления зависимостей

```text
вендорские входы / дампы
        ↓
патчеры и генераторы (data/xe, release)
        ↓
собственные исходники (data/share/src или work/dev/<ветка>)
        ↓
сборочные скрипты и подписывающие шаги
        ↓
артефакты / релизный срез / планшетная проверка
```

Это рабочая модель. Для `nvtbb`, `elishpcie`, `elishbat`, `elishbl`, `elishusb`,
`elishlink`, audio, sleep-observation и GPU experiment family имеют
подтверждённые отдельные манифесты; для остальных модулей это ещё
остаётся задачей аудита.

## Наблюдаемые источники энтропии

1. **Несколько временных поколений.** `work/dev/` содержит длинные цепочки `p1*`
   и `p2*`; текущий handoff указывает на `p2j/p2k`, но это не делает остальные
   каталоги автоматически удаляемыми.
2. **Дубли между исходниками и релизом.** Одноимённые файлы есть в
   `data/share/src/*` и `release/drivers/*`; проверенные пары имеют разные SHA-256
   для `elishpcie.c`, `elishbl.c` и `elishbat.c`, а `phytbl.h` совпадает.
3. **Копии внутри подсистем.** В `data/share/src/` повторяются `nvtbb.c/.inf`,
   `smmu.h`, `glink_client.h`, аудио-заголовки и WaveRT-файлы. Само совпадение имени
   не доказывает одинаковую семантику.
4. **Смешение ролей.** `data/xe/elish-windows` документирует дерево драйверов,
   `release/` публикует другой срез, а `work/dev` хранит промежуточные варианты.
   Правило выбора авторитетного источника не формализовано машинно.
5. **Отдельные Git-контуры.** Корень `C:\elish-pc` не является Git-репозиторием,
   но `release/` и `data/xe/elish-windows/` содержат собственные `.git`.
6. **Разная глубина публичных границ.** `release/touch` уже принимает firmware как
   вход сборки и генерирует header в output-каталоге, тогда как старые `data/share`
   варианты хранят большие headers рядом с исходником. Это полезный образец
   целевой границы, но не универсальное правило без проверки лицензий и контрактов.

## Уже существующие авторитетные документы

- `docs/MODULES-2026-11-15.md` — наиболее полная таблица подсистем и явно
  перечисленные расхождения канонических исходников.
- `docs/KNOWLEDGE.md` — правила доверия и границы сохраняемых материалов.
- `work/tasks/NEXT.md` — свежий операционный handoff, прежде всего для GPU.

Машинно проверяемые границы текущего среза находятся в
`SOURCE-REGISTRY.json`; `verify-source-registry.ps1` проверяет 42 модуля, 399
путей, 415 containment references, 150 top-level JSON/PS1/MD task artifacts и
0 nested task artifacts outside the intentional `quarantine` boundary;
восемь зафиксированных эквивалентностей
файлов. Отдельные
`verify-open-decisions.ps1` требует явного вопроса и безопасного следующего
шага для каждого unresolved/candidate/active/external authority (сейчас 26
модулей, 26 status checks и 67 evidence paths), `verify-auxiliary-subsystems.ps1` проверяет 69 файлов шести
auxiliary-модулей. `verify-platform-subsystems.ps1` дополнительно проверяет
48 файлов, 10 equivalence-групп и 5 separation-проверок для EPSS, qcgpio,
qcpep patcher и SLPI/sensors.
`verify-wireless-subsystems.ps1` дополнительно проверяет 22 файла, 2
equivalence-группы и 4 separation-проверки для Bluetooth/WLAN package and
patcher boundaries.
`verify-wireless-callers.ps1` проверяет 2 статические WLAN installer/retry
группы; runtime/device execution и Bluetooth caller absence не утверждаются.
`verify-wlan-state-ownership.ps1` проверяет 6 state records, 32 tracked paths,
две exact-copy группы и 6 unresolved decisions; operational owner не выбирается.
`verify-orchestration-contracts.ps1` проверяет 10 static package/ACPI/sleep/
variant-control contracts; пять остаются `unresolved`, runtime dependency не
заявляется.
`ROOT-OPERATIONS-BOUNDARY.json` отдельно каталогизирует 19 root operational
files; они policy-gated, `not-executed` и `never-auto-run`, поэтому не входят в
path-bearing registry.
`verify-error-retry-contracts.ps1` проверяет 7 explicit error/retry/rollback
records и 9 product decisions; он не запускает install/uninstall/retry paths.
`verify-observability-contracts.ps1` фиксирует 4 external observability
artifacts, 6 writers и 4 readers для sleep/WLAN, оставляя owner null и
`driver.elishobs` без persistent artifact.
`verify-historical-trees.ps1` проверяет 15 historical/evidence файлов, одну
доказанную копию notes и separation touch artifacts.
`verify-data-share-boundary.ps1` покрывает все 19 immediate-child каталогов
`data/share`; это semantic coverage, а не vendor-content validation.
`verify-tools-audit.ps1` дополняет эту boundary двумя отдельными
non-canonical tools: четырьмя static `nbdsrv` callers и provider contract для
`nvtspi`, без доказательства локального output lineage.
`verify-i2c-audit.ps1` аналогично разделяет external `qci2c` closure и
неподтверждённый `cs35probe.sys` artifact.
`verify-gpu-data-share-audit.ps1` инвентаризирует 24 retained GPU binaries в
12 signed/unsigned families без canonical/deployment claim.
`verify-win-staging-audit.ps1` покрывает 102 файла смешанного Windows staging
ровно шестью функциональными группами.
`verify-caller-coverage.ps1` проверяет complement callerEvidence: 10 покрытых
модулей и 32 explicit uncovered записи, не объявляя глобальное отсутствие
caller-ов; registry/graph/evidence paths проходят containment и forbidden-path
guards.
`ARCHITECTURE-ACCEPTANCE.json` фиксирует 10 acceptance criteria и 12 scope
layers, их status, evidence, blocker question и safe next step;
`verify-architecture-acceptance.ps1` запрещает потерю критерия/слоя и не
позволяет claim completion; текущий прогон проверил 62 evidence paths.
`verify-data-xe-coverage.ps1` добавляет responsibility mapping для всех 23
top-level `data/xe` trees, включая mixed/protected overlays.
`verify-work-dev-boundary.ps1` покрывает все 114 immediate-child каталогов
`work/dev`: 36 patch-chain entries, 16 registry-referenced entries, один
protected-excluded `signed` entry и 61 inventory-only entry. Это visibility
gate, не выбор канона и не разрешение на удаление.
`verify-chg-family.ps1` дополнительно проверяет 10 `elishbat` source nodes,
семь lineage edges, точное равенство `chg-ctl6` с release-источником и четыре
package-caller требования.
`verify-backlight-family.ps1` проверяет семь `elishbl`/companion nodes, две
lineage edges, две exact equivalence-группы и четыре live/deploy scripts,
которые явно помечены `not-executed`.
`verify-thermal-ownership.ps1` дополняет hash-gate статическим set из четырёх
потенциальных EPSS writers, invariant `maxConcurrentWriters=1` и unresolved
`ExitBootServices → Windows` handoff; deployment/source execution остаётся
`not-executed`.
SMMU HUPCF audit также запускается в Windows PowerShell 5.1 без PS7-only
`Convert.FromHexString`, а thermal ownership manifest читается как UTF-8.
`verify-auxiliary-subsystems.ps1` также проверяет один shared-state contract
для IPCC `GSIV 0x105`: участники `driver.elishipcc` и
`platform.qcpep-patcher` перечислены, но owner остаётся `null`.
`verify-elishnt-family.ps1` проверяет восемь observer source nodes, шесть
lineage edges, одну exact-copy группу и staged r6-r10 caller contract.
`verify-wifi-experiment-boundary.ps1` покрывает шесть оставшихся `wifi-*`
directories и отделяет три registry-referenced candidates от diagnostic,
device-scope и UEFI-artifact evidence.
`verify-sleep-family.ps1` покрывает три `sleep-*` каталога, 13 legacy
consumers и exact helper equivalence; `verify-gpu-experiment-family.ps1`
покрывает 11 GPU-каталогов, два source candidates, девять patch/evidence
веток и три общих helper-файла. Оба gate требуют `not-executed`.
`verify-release-exclusions.ps1` проверяет четыре protected zones, восемь
forbidden path terms и 18 binary/firmware exclusions; публичный release gate
остаётся `manual-review-required`.
`verify-license-boundaries.ps1` находит 18 license/notice files в трёх
объявленных roots, проверяет две обязательные attribution-записи и оставляет
`DeletionCandidates=0`/`ManualReview=required`.
`verify-toolchain-cache.ps1` фиксирует один удалённый active duplicate cache:
1098 файлов остаются в recoverable quarantine, а `chg-ctl6/.toolchain` —
retained cache с восстановлением из двух vendor nupkg. `p1u` теперь ссылается
на retained cache и закреплён stale-caller/header-SHA guard; migration state
отделён от build/device execution state.
`verify-subsystem-catalog.ps1` строит logical catalog view из registry без
второго path manifest; owner/lifecycle остаются явно unassigned/not represented.
Для WaveRT `WAVE-RT-CONTRACT.json` хранит unresolved profile decision, а
`audit-audio-package.ps1` и `verify-audio-entrypoints.ps1` получают candidate,
package и consumer paths через registry; текущий `pack1` DspLife conflict
остаётся видимым и не считается решённым. Contract gate также требует
`canonicalClaim=false`, `not-executed` и полные три profile fields.
Для внешнего UEFI добавлен `UEFI-MIGRATION-PREP.json` и
`verify-uefi-migration-prep.ps1`: 10 локальных boundary paths проверяются, но
результат остаётся `BLOCKED`, пока внешний commit/hash-manifest не объявлен.
Сверка верхнеуровневых каталогов `data/share/src` даёт
`UnregisteredCount=0`, а `verify-data-xe-boundary.ps1` покрывает все 23
непосредственных дерева `data/xe`. Это не
выбирает канон там, где семантика различается, а защищает уже доказанные связи
от незаметного дрейфа.

## Неизвестно

- Полный граф вызовов и сборки по всем подсистемам.
- Какие исторические ветви всё ещё нужны как воспроизводимые источники.
- Можно ли безопасно синхронизировать `release/` с `data/share/src/` без смены
  внешнего контракта.
- Какой из двух `elishgpu` source candidates владеет root-observer contract и
  являются ли qcdx p1/p2 outputs только диагностическими артефактами.
- Может ли `sleep-measure` и read-only часть `sleep-ready` заменить legacy
  `pack1` observers без потери caller/result contracts.
