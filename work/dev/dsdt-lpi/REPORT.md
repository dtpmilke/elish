# dsdt-lpi — ступенчатые `_LPI` для elish (SM8250)

Задача: в песочнице `C:\elish-pc\work\dev\dsdt-lpi` подготовить варианты DSDT, возвращающие
глубокие ACPI idle-состояния, которые сейчас выключены флагами (`Flags=0`) патчем
`data\xe\elish-acpi\patch_v7r.py`. Оригиналы не менялись, образ UEFI не собирался, планшет
не трогали. Всё ниже — только локальный анализ AML/ASL и подготовка файлов.

## 0. Коротко

* Активная таблица: `work\dev\d2-acpi\d2-zf0-ur20-DSDT.aml`, **sha1 `f2422b93c716b27fc684089d728898b85eef30ae`**,
  436203 байта, 10 пакетов `_LPI`, 35 состояний.
* В ней разрешён только `C1` (WFI): у всех `C2/C3/C4`, `L3Cluster.D2/D4` и `platform.DRIPS`
  `Flags=0`. Это ровно результат `patch_v7r.py`.
* Стоковый elish и MTP 8250/8150/8350 имеют другой профиль:
  `C1=1, C2=0, C3=1, C4=1, D2=0, D4=1, DRIPS=1`. Родительские цепочки у всех таблиц одинаковые:
  `C2/C3 → D2`, `C4 → D4`, `D4 → DRIPS`.
* Сделаны три варианта (только байты `Flags` + checksum, длина не менялась):

  | Вариант | Что включено | sha1 | checksum |
  |---|---|---|---|
  | **S1** | `D2 + C3` (все 8 CPU) | `03d7a10dd28296de006223cf724152eb5b4347ab` | `0x46` |
  | **S2** | S1 + `C4 + D4` | `e07b71b7e61e4a44d4f511b5847409bba298bd4b` | `0x3D` |
  | **S3** | как MTP: `C3 + C4 + D4 + DRIPS`, `D2=0` | `24e12712dc33009e5205958718f5cff69a9d7836` | `0x3D` |

* **Главный нюанс:** в MTP/стоке `C3` имеет `Flags=1`, но его parent `D2` имеет `Flags=0`.
  По семантике Linux выключенный D2 пропускается на уровне CLUS, поэтому `C3` там
  не композитится, а реальная глубокая цепочка — `C4 → D4 → DRIPS`. При этом `D4`
  включается своим флагом и даёт `C4+D4` уже без DRIPS; DRIPS нужен только для
  следующего, системного уровня. Windows/fxppm может считать иначе; S2 проверяет
  именно это.
* **Флаги — необходимое, но не достаточное условие.** В живом реестре qcpep сейчас
  `EnableACPILPIPEP=0`, `DisableSystemLPM=1`; пока это так, LPI-путь PEP выключен и DRIPS
  не появится. Включать их — отдельный рискованный шаг, только под kd.
* **Что требуется от человека:** собрать образы (команда в §9), подтвердить SSDT `resi14`
  (`c651f6cd`), решить вопрос с ключами qcpep и провести прогоны под kd. Доступа/секретов
  от нас не требуется; ничего не прошивалось и не подписывалось.

---

## 1. Как читать `_LPI`

`_LPI` — ACPI-объект «Low Power Idle States». Пакет:

```
Revision, LevelId, Count,
Package { MinResidency, WakeLatency, Flags, ArchFlags,
          ResidencyCounterFrequency, EnableParentState,
          EntryMethod, ResidencyCounter, UsageCounter, StateName } × Count
```

Ключевые поля:

* **Flags** — бит 0: 1 = состояние разрешено, 0 = запрещено. В Linux это
  `ACPI_LPI_STATE_FLAGS_ENABLED` (`processor_idle.c:1115`), состояние без бита
  пропускается (`:1134`).
* **EnableParentState** — 1-based индекс состояния в родительском контейнере.
  Это зависимость: `C2/C3` ссылаются на `D2`, `C4` — на `D4`, `D4` — на `DRIPS`.
* **ArchFlags** — для ARM64 Linux 0 означает retention, ненулевое — power-down
  (`arch/arm64/kernel/cpuidle.c`, `ARM64_LPI_IS_RETENTION_STATE`).
* **EntryMethod** — либо integer (для контейнеров), либо Buffer с GAS. В этой таблице
  у CPU это `FFixedHW` GAS: `C1` — `0xFFFFFFFF` (WFI), `C2` — `0x2`, `C3` — `0x40000003`,
  `C4` — `0x40000004`. `0x40000000` — бит PSCI StateType «power down»; это не MMIO-адрес.
* **Residency/Usage Counter** — GAS `SystemMemory`, ширина 0, адрес 0, то есть не
  реализованы; ОС считает резидентность сама.

---

## 2. Фактическая таблица активного DSDT

Файл `d2-zf0-ur20-DSDT.aml` (sha1 `f2422b93…`, 436203 байта). Заголовок:
`DSDT`, length `0x6A7EB`, checksum `0x4F`, OEM `QCOMM/SDM8250`, revision 3,
compiler `MSFT 0x05000000`. ASL: `work\dev\d2-acpi\d2-zf0-ur20-DSDT.dsl`
(дизассемблер 20260408).

### 2.1. Состояния

Значения min/wake — микросекунды, как в AML.

| Контейнер | Состояние | Min | Wake | Flags | Arch | Parent | EntryMethod |
|---|---|---:|---:|---:|---:|---:|---|
| SYSM | `platform.DRIPS` | 9500 | 6000 | **0** | `0x20` | 0 | int `0xC300` |
| CLUS | `L3Cluster.D2` | 5900 | 3000 | **0** | 0 | 0 | int `0x20` |
| CLUS | `L3Cluster.D4` | 6000 | 3300 | **0** | 0 | 1 → DRIPS | int `0x40` |
| CPU0–3 | `KryoSilverN.C1` | 0 | 0 | **1** | 0 | 0 | GAS FFH `0xFFFFFFFF` |
| CPU0–3 | `KryoSilverN.C2` | 400 | 100 | **0** | 0 | 1 → D2 | GAS FFH `0x2` |
| CPU0–3 | `KryoSilverN.C3` | 1890 | 461 | **0** | 1 | 1 → D2 | GAS FFH `0x40000003` |
| CPU0–3 | `KryoSilverN.C4` | 3934 | 909 | **0** | 1 | 2 → D4 | GAS FFH `0x40000004` |
| CPU4–6 | `KryoGoldN.C1` | 0 | 0 | **1** | 0 | 0 | GAS FFH `0xFFFFFFFF` |
| CPU4–6 | `KryoGoldN.C2` | 400 | 100 | **0** | 0 | 1 → D2 | GAS FFH `0x2` |
| CPU4–6 | `KryoGoldN.C3` | 952 | 621 | **0** | 1 | 1 → D2 | GAS FFH `0x40000003` |
| CPU4–6 | `KryoGoldN.C4` | 4488 | 1461 | **0** | 1 | 2 → D4 | GAS FFH `0x40000004` |
| CPU7 | `KryoPrime0.C1` | 0 | 0 | **1** | 0 | 0 | GAS FFH `0xFFFFFFFF` |
| CPU7 | `KryoPrime0.C2` | 400 | 100 | **0** | 0 | 1 → D2 | GAS FFH `0x2` |
| CPU7 | `KryoPrime0.C3` | 3990 | 1000 | **0** | 1 | 1 → D2 | GAS FFH `0x40000003` |
| CPU7 | `KryoPrime0.C4` | 4490 | 1500 | **0** | 1 | 2 → D4 | GAS FFH `0x40000004` |

Цепочка целиком:

```
C1  (parent 0)                    — WFI
C2  (parent 1 -> D2)              — D2 выключен => C2 недостижим
C3  (parent 1 -> D2)              — D2 выключен => C3 недостижим
C4  (parent 2 -> D4)              — D4 выключен => C4 недостижим
D2  (parent 0)                    — выключен
D4  (parent 1 -> DRIPS)           — DRIPS выключен => D4 недостижим
DRIPS (parent 0)                  — выключен
```

### 2.2. Смещения байтов `Flags`

Все `Flags` в этой таблице — одно-байтовые `ZeroOp`/`OneOp` (`0x00`/`0x01`),
поэтому патч `0x00 → 0x01` не меняет длину пакета.

| CPU | C1 | C2 | C3 | C4 |
|---|---:|---:|---:|---:|
| CPU0 KryoSilver0 | `0x0631E0` | `0x06323C` | `0x063299` | `0x0632F6` |
| CPU1 KryoSilver1 | `0x063384` | `0x0633E0` | `0x06343D` | `0x06349A` |
| CPU2 KryoSilver2 | `0x063529` | `0x063585` | `0x0635E2` | `0x06363F` |
| CPU3 KryoSilver3 | `0x0636CE` | `0x06372A` | `0x063787` | `0x0637E4` |
| CPU4 KryoGold0 | `0x063873` | `0x0638CD` | `0x063928` | `0x063983` |
| CPU5 KryoGold1 | `0x063A10` | `0x063A6A` | `0x063AC5` | `0x063B20` |
| CPU6 KryoGold2 | `0x063BAD` | `0x063C07` | `0x063C62` | `0x063CBD` |
| CPU7 KryoPrime0 | `0x063D4A` | `0x063DA5` | `0x063E01` | `0x063E5D` |

| Состояние | Смещение Flags | Текущее значение |
|---|---:|---:|
| `platform.DRIPS` | `0x0630A5` | 0 |
| `L3Cluster.D2` | `0x063120` | 0 |
| `L3Cluster.D4` | `0x063168` | 0 |

Заголовок таблицы: length — offset 4 (не менялся), checksum — offset 9.

### 2.3. ASL-фрагменты

Ниже ASL в сокращённом виде: байты `Buffer` показаны без префиксов `0x`.

`platform.DRIPS` (`d2-zf0-ur20-DSDT.dsl:90698-90731`):

```asl
Name (_LPI, Package (0x04) {
    Zero, 0x01000000, One,
    Package (0x0A) {
        0x251C, 0x1770, Zero, 0x20, Zero, Zero, 0xC300,
        Buffer (0x11) { 82 0C 00 00 00 00 00 00 00 00 00 00 00 00 00 79 00 },
        Buffer (0x11) { ... },
        "platform.DRIPS"
    }
})
```

`L3Cluster.D2` (`:90737-90766`) и `D4` (`:90768-90792`) — аналогично, `Flags=Zero`,
`Parent=Zero/One`, `EntryMethod=0x20/0x40`.

`CPU0._LPI` (`:90803-90935`):

```asl
Package (0x0A) { 0x0762, 0x01CD, Zero, One, Zero, One,
    Buffer (0x11) { 82 0C 00 7F 20 00 03 03 00 00 40 00 00 00 00 79 00 },
    ... , "KryoSilver0.C3" }

Package (0x0A) { 0x0F5E, 0x038D, Zero, One, Zero, 0x02,
    Buffer (0x11) { 82 0C 00 7F 20 00 03 04 00 00 40 00 00 00 00 79 00 },
    ... , "KryoSilver0.C4" }
```

То есть `C3/C4` — это GAS `FFixedHW`, width `0x20`, access `0x03`,
address `0x40000003`/`0x40000004`, а не ссылки на методы.

---

## 3. Сравнение: активный vs стоковый vs MTP

Проверено тем же парсером по сырым AML (не по пересказу). Родительские поля у всех
пяти таблиц одинаковые: `C2=1, C3=1, C4=2, D2=0, D4=1, DRIPS=0`.

| Таблица | sha1 | C1 | C2 | C3 | C4 | D2 | D4 | DRIPS |
|---|---|---|---|---|---|---|---|---|
| **Активная d2-zf0-ur20** | `f2422b93…` | 1 | 0 | **0** | **0** | **0** | **0** | **0** |
| Стоковый elish (`elish-orig-DSDT.aml`) | `622df4c4…` | 1 | 0 | 1 | 1 | 0 | 1 | 1 |
| MTP8250 (`DSDT_8250_MTP.aml`) | `c09ebd4d…` | 1 | 0 | 1 | 1 | 0 | 1 | 1 |
| MTP8150 (`DSDT_8150_MTP.aml`) | `da5ae26b…` | 1 | 0 | 1 | 1 | 0 | 1 | 1 |
| MTP8350 (`DSDT_8350_MTP.aml`) | `a1bca4c6…` | 1 | 0 | 1 | 1 | 0 | 1 | 1 |

Вывод: активная таблица отличается от стока/MTP **только** обнулением флагов глубоких
состояний (плюс посторонние патчи вроде `UR20 _STA`, к `_LPI` не относящиеся). S3 по
флагам — точная копия стока/MTP8250.

### 3.1. Важная поправка к прошлому разбору

В `20261106-152123-lpi-tree.answer.md` строки `Silver3`/`Gold2` в таблице latency были
перепутаны. По фактическому AML (и по `d2-zf0-ur20`, и по `elish-v8g-h1only`):

* `KryoSilver0–3` (CPU0–3): C3 `1890/461`, C4 `3934/909`;
* `KryoGold0–2` (CPU4–6): C3 `952/621`, C4 `4488/1461`;
* `KryoPrime0` (CPU7): C3 `3990/1000`, C4 `4490/1500`.

Это не влияет на флаги, но влияет на оценку min-residency/wake для конкретных ядер.

### 3.2. Аномалия `C3`/`D2`

В MTP и стоке `C3.Flags=1`, но `D2.Flags=0`, хотя `C3.EnableParentState=1` (то есть D2).
Под Linux `flatten_lpi_states()` проверяет `flags` на каждом уровне и пропускает
выключенный parent, поэтому `C3` в такой таблице **не композитится**; остаётся
`C4 → D4 → DRIPS`. Это объясняет, почему MTP может работать с `D2=0`: глубокая
цепочка идёт через C4, а `C3=1` — «номинальный» флаг.

Важно не перепутать уровни: `D4` **не** требует enabled `DRIPS` для композита
`C4+D4`. Linux добавляет `C4+D4` уже на уровне CLUS, потому что у D4 `Flags=1`;
`DRIPS=0` лишь не даёт следующему уровню собрать `C4+D4+DRIPS`. Поэтому S2 —
реальный cluster-L3 тест, а не no-op.

Для Windows/fxppm это не доказано. Возможны два варианта:

1. Windows тоже требует enabled parent → S3 даёт только `C4+D4+DRIPS`, а `C3` в S3
   недостижим; S1 и S2 (где D2 включён) дают реальный C3.
2. Windows не требует enabled parent, а использует parent только как параметры →
   `C3` в S3 достижим, а S2 с `DRIPS=0` даёт `C4+D4` без system DRIPS.

Именно поэтому S2 имеет смысл как диагностический вариант, а не как «ещё один шаг
к DRIPS».

---

## 4. Почему такие состояния и что означает PSCI

### 4.1. C1/C2/C3/C4

* **C1** — WFI: GAS `FFixedHW` с адресом `0xFFFFFFFF`, `ArchFlags=0`. Это единственное
  состояние, которое было разрешено в v8g.
* **C2** — retention: GAS `FFixedHW` с адресом `2`, `ArchFlags=0`. В стоке и всех MTP
  `C2.Flags=0`; в наших вариантах он тоже не включается. Это отдельный селектор,
  не входящий в цепочку C3/C4; его включение — отдельный эксперимент.
* **C3/C4** — power-down: `ArchFlags=1`, GAS address `0x40000003`/`0x40000004`.
  `0x40000000` — бит PSCI StateType «power down»; младшие биты — state ID. То есть
  это запросы `PSCI CPU_SUSPEND` с power-down, а не MMIO.
* **D2/D4/DRIPS** — контейнерные/системные состояния. У них `EntryMethod` — integer
  (`0x20`, `0x40`, `0xC300`), а не GAS. Это opaque-селекторы платформы; Linux для
  integer-parent складывает адрес ребёнка с адресом parent, но точная семантика
  Windows/qcpep не документирована. Нельзя считать `0x20/0x40/0xC300` адресами.

### 4.2. Поддержка со стороны SM8250 / UEFI / TZ

* В Linux DT для SM8250 объявлены CPU idle states с
  `arm,psci-suspend-param = <0x40000004>` (min residency 3934 для little и 4488 для big)
  и cluster state `<0x4100c244>` (min 9987). Это доказывает, что **state 4** и кластерный
  collapse на этом SoC в Linux-мире поддержаны.
* Для **state 3** (`0x40000003`) аналогичного DT-объявления нет: он встречается только
  в ACPI. Поэтому S1 (C3+D2) — не обязательно «самый безопасный»: если TZ/UEFI не
  реализует PSCI state 3, первое же глубокое idle может привести к зависанию. C4
  (state 4) — единственный CPU power-down, подтверждённый DT.
* UEFI (Mu-Silicium) не прошит; образы грузятся через `fastboot boot`/APK. PSCI и
  фактический collapse выполняет связка UEFI/TZ/AOP; ACPI-флаги лишь разрешают ОС
  выбрать состояние. Если TZ отвергает state, ОС может не проснуться — отсюда правило
  «первый запуск только под kd».
* `platform.DRIPS` — системное состояние. В qcpep ему соответствует LPR-режим
  `platform`/`DRIPS` (RVA `0x15360`, enter `0x15DB0`, exit `0x16050`). По предыдущему RE
  qcpep получает LPI-нотификации `0x22–0x28`, а в `LPI_SUPPORTED` возвращает
  `OverrideLpiStates=0` — «использовать ACPI». Значит, флаги `_LPI` для него закон.

### 4.3. Латентности и минимальная резидентность

По полям ACPI композитные значения (арифметика, не измерение):

| Цепочка | Min residency | Wake latency (Silver / Gold / Prime) |
|---|---:|---|
| `C2 + D2` (не включаем) | 5900 | 3100 / 3100 / 3100 |
| `C3 + D2` (S1) | 5900 | 3461 / 3621 / 4000 |
| `C4 + D4` (S2, без DRIPS) | 6000 | 4209 / 4761 / 4800 |
| `C4 + D4 + DRIPS` (S3) | 9500 | 10209 / 10761 / 10800 |

То есть C3-путь требует простоя примерно ≥5.9 мс, cluster-L3 `C4+D4` — ≥6.0 мс,
полный C4-путь с DRIPS — ≥9.5 мс, а суммарная латентность пробуждения C4-пути
~10.2–10.8 мс. Короткие idle (между прерываниями) эти состояния не выберут; для
проверки нужен длительный простой (секунды/минуты), а не «подождать пару секунд».
Windows может считать латентность иначе, но порядок величины такой.

---

## 5. Варианты S1/S2/S3

### 5.1. Матрица флагов

| Состояние | S1 | S2 | S3 |
|---|---:|---:|---:|
| `C1` (все CPU) | 1 | 1 | 1 |
| `C2` (все CPU) | 0 | 0 | 0 |
| `C3` (все CPU) | **1** | **1** | **1** |
| `C4` (все CPU) | 0 | **1** | **1** |
| `L3Cluster.D2` | **1** | **1** | 0 |
| `L3Cluster.D4` | 0 | **1** | **1** |
| `platform.DRIPS` | 0 | 0 | **1** |

S1 — минимальный шаг: включаем D2 и C3, чтобы C3 стал реально композитимым.
C2 не включаем: в стоке/MTP он 0, это отдельный retention-селектор.
S2 — S1 + C4 + D4, но без DRIPS. По семантике Linux `D4.Flags=1` достаточно, чтобы
собрать `C4+D4` на уровне CLUS; `DRIPS=0` лишь не даёт добавить system DRIPS. То есть
S2 — реальный cluster-L3 тест (`C3+D2` и `C4+D4`), а не no-op. Для Windows это
одновременно проверка, считает ли он parent-флаг DRIPS обязательным для D4.
S3 — профиль MTP/стока: C3/C4/D4/DRIPS=1, D2=0. При строгой семантике C3 gated by D2=0,
зато `C4 → D4 → DRIPS` полностью разрешён.

### 5.2. Изменённые байты

Все изменения — `0x00 → 0x01`; других отличий, кроме checksum, нет.

| Состояние | Смещение | S1 | S2 | S3 |
|---|---:|---|---|---|
| `platform.DRIPS` | `0x0630A5` | — | — | 0→1 |
| `L3Cluster.D2` | `0x063120` | 0→1 | 0→1 | — |
| `L3Cluster.D4` | `0x063168` | — | 0→1 | 0→1 |
| CPU0 `C3` | `0x063299` | 0→1 | 0→1 | 0→1 |
| CPU0 `C4` | `0x0632F6` | — | 0→1 | 0→1 |
| CPU1 `C3` | `0x06343D` | 0→1 | 0→1 | 0→1 |
| CPU1 `C4` | `0x06349A` | — | 0→1 | 0→1 |
| CPU2 `C3` | `0x0635E2` | 0→1 | 0→1 | 0→1 |
| CPU2 `C4` | `0x06363F` | — | 0→1 | 0→1 |
| CPU3 `C3` | `0x063787` | 0→1 | 0→1 | 0→1 |
| CPU3 `C4` | `0x0637E4` | — | 0→1 | 0→1 |
| CPU4 `C3` | `0x063928` | 0→1 | 0→1 | 0→1 |
| CPU4 `C4` | `0x063983` | — | 0→1 | 0→1 |
| CPU5 `C3` | `0x063AC5` | 0→1 | 0→1 | 0→1 |
| CPU5 `C4` | `0x063B20` | — | 0→1 | 0→1 |
| CPU6 `C3` | `0x063C62` | 0→1 | 0→1 | 0→1 |
| CPU6 `C4` | `0x063CBD` | — | 0→1 | 0→1 |
| CPU7 `C3` | `0x063E01` | 0→1 | 0→1 | 0→1 |
| CPU7 `C4` | `0x063E5D` | — | 0→1 | 0→1 |
| checksum | `0x000009` | `0x4F→0x46` | `0x4F→0x3D` | `0x4F→0x3D` |

Итого: S1 — 9 флагов + checksum = 10 байт; S2/S3 — 18 флагов + checksum = 19 байт.
Длина таблицы (offset 4) не менялась; checksum пересчитан так, что `sum(bytes) & 0xFF == 0`.

### 5.3. ASL-diff (сокращённо)

Полные diff’ы: `out\diff-S1.txt`, `out\diff-S2.txt`, `out\diff-S3.txt`.
Во всех трёх — только строки `Zero` → `One` в третьем элементе пакета состояния.

```diff
@@ L3Cluster.D2
                         0x170C,
                         0x0BB8,
-                        Zero,
+                        One,
                         Zero,
                         Zero,

@@ KryoSilver0.C3
                             0x0762,
                             0x01CD,
-                            Zero,
+                            One,
                             One,
                             Zero,

@@ platform.DRIPS (только S3)
                     0x251C,
                     0x1770,
-                    Zero,
+                    One,
                     0x20,
                     Zero,
```

То же самое повторяется для C3/C4 всех восьми CPU; в S2/S3 дополнительно
`L3Cluster.D4`, в S3 — `platform.DRIPS`.

---

## 6. Проверка артефактов

* Дизассемблер: `C:\elish-pc\tools\dl\iaslzip\iasl.exe`, версия **20260408** (та же,
  что делала `d2-zf0-ur20-DSDT.dsl`).
* Для base и S1/S2/S3: `iasl -d` → `Parsing completed`, `Disassembly completed`,
  exit code 0, ошибок/предупреждений нет. Сообщение «File appears to be binary…» —
  обычное уведомление для AML, не ошибка.
* ASL-diff с base: S1 `-9/+9`, S2 `-18/+18`, S3 `-18/+18` строк; все изменения —
  ровно `Zero` → `One` в `Flags`.
* Побайтовый diff с base: S1 10 байт (9 флагов + checksum), S2/S3 19 байт
  (18 флагов + checksum); иных отличий нет.
* `length` в заголовке == размеру файла; `sum(bytes) & 0xFF == 0` для всех вариантов.
* **Живых измерений нет:** планшет не подключался, kd не запускался, образ не
  собирался. Всё выше — статическая проверка.

Артефакты:

| Файл | Что |
|---|---|
| `out\d2-zf0-ur20-lpi-base.aml` | копия исходной таблицы, sha1 `f2422b93…` |
| `out\d2-zf0-ur20-lpi-S1.aml` | S1, sha1 `03d7a10d…` |
| `out\d2-zf0-ur20-lpi-S2.aml` | S2, sha1 `e07b71b7…` |
| `out\d2-zf0-ur20-lpi-S3.aml` | S3, sha1 `24e12712…` |
| `out\diff-S1.txt` … `S3` | ASL-diff с base |
| `out\build.txt` | вывод генератора: полный список изменённых байт |
| `out\verify.txt` | результаты жёстких проверок |
| `out\iasl-*.log` | логи `iasl -d` |
| `out\lpi-*.json`, `dump-*.txt`, `compare-tables.txt` | разбор и сравнение таблиц |
| `lpi_tool.py` | парсер/патчер `_LPI` |
| `verify_outputs.py` | проверка вариантов (флаги, длина, checksum, diff) |
| `asl_diff.py` | diff ASL без заголовка |
| `compare_tables.py` | сравнение флагов/родителей/latency по таблицам |

---

## 7. Риски по этапам

### S1 — `D2 + C3`

* **Средний риск.** Включает PSCI power-down state 3 и кластерный D2. Если TZ/UEFI
  не поддерживает state 3, возможен hang/BSOD на первом глубоком idle.
* C3 имеет меньшие min-residency/wake, чем C4-путь, поэтому первой глубокой
  цепочкой станет именно он; это позволяет проверить C3 без D4/DRIPS.
* C2 не включён; если понадобится проверить retention, это отдельная правка.
* Если S1 виснет — это не обязательно D2: сначала проверить, не является ли
  виновником state 3 (в DT его нет). S2 в этом случае **не** поможет: в нём C3 тоже
  включён. Для изоляции нужен отдельный вариант `C3=0 + C4+D4` (и/или `+DRIPS`);
  в комплект S1/S2/S3 он не входит.

### S2 — S1 + `C4 + D4`, DRIPS=0

* **Средний/высокий риск, cluster-level.** `D4.Flags=1` достаточно для `C4+D4` на
  уровне CLUS (Linux); `DRIPS=0` лишь не даёт system DRIPS. То есть S2 реально
  разрешает `C4+D4` (L3 collapse) без system DRIPS. Это выше риска S1 (`C3+D2`),
  но ниже S3 (полный system collapse). Если Windows требует DRIPS для D4, S2
  окажется no-op — это и есть проверка.
* Если Windows войдёт в D4 без DRIPS, system-level координация (AOP/RPMh/PDC)
  может не сработать → hang. Поэтому S2 не «безопаснее» S3 автоматически.

### S3 — профиль MTP (`C3+C4+D4+DRIPS`)

* **Самый высокий риск.** Разрешает полную цепочку `C4 → D4 → DRIPS` (а при
  лояльной семантике — и `C3`). Это системный collapse: AOP/RPMh sleep AMC,
  PDC, ICB, дисплей, wake-источники.
* По журналу проекта, sleep-AMC qcpep строится по таблицам SM8150; для SM8250
  это может быть неверным. Это отдельный риск, не устраняемый флагами DSDT.
* Именно этот профиль соответствует стоку/MTP, поэтому он — «правильная форма»
  для проверки; но первый прогон только под kd, с готовым откатом.

### Общие блокеры/ловушки

1. **LPI-путь qcpep выключен.** В аудите 2026-11-06:
   `EnableACPILPIPEP=0`, `DisableSystemLPM=1` (и в
   `HKLM\SYSTEM\CurrentControlSet\Services\qcpep\Parameters`, и в
   `...\Enum\ACPI\QCOM2519\<instance>\Device Parameters\Parameters`).
   INF-эталон: `1/0`. Пока ключи не переставлены, флаги DSDT не дадут DRIPS.
2. **`EnableProcessorManagement` не трогать.** Живое значение 0; `1` ранее давал
   BSOD `0x7E`. Не запускать `pep-params-restore.ps1` (он ставит EPM=1).
3. **kd подавляет DRIPS.** Первый запуск — под kd (поймать hang), но измерять
   DRIPS/`sleepstudy` — только на отдельной загрузке с `bcdedit /debug off`.
4. **`Flags=0` — не «ошибка декодирования».** Это осознанный патч v7r; его причина —
   зависания на глубоких состояниях. Возврат флагов — это возврат к риску, а не
   «исправление опечатки».
5. **Счётчики `_LPI` не реализованы** (GAS 0/0); резидентность считает ОС, поэтому
   `Sleep_*`/AOSS — независимый источник.
6. **Event 55 не является критерием.** «ACPI Idle (LPI) States (4)» — число
   перечисленных записей, а не разрешённых. Смотреть `IdleStates`/флаги.

---

## 8. Порядок включения и откат

Правила проекта (`docs/RUNBOOK.md`): одна правка = одна загрузка; согласие пользователя
на каждую загрузку/деплой; перед qcpep — бэкап `win`; kd запущен **до** загрузки
(`Start-Process ... kdwrap.ps1`, лог с чистого листа); после загрузки другого образа —
`startoverride-fix`, проверить QCDX `Start=4`, `armed=False`.

Рекомендуемый порядок (одна правка на загрузку, первый запуск под kd):

1. **Шаг 0 (опционально, но желательно):** на текущем образе `3c130a93` включить
   только qcpep LPM-ключи (`EnableACPILPIPEP=1`, `DisableSystemLPM=0`, EPM оставить 0)
   в обоих ключах (пара ключей — один логический шаг), перезагрузиться под kd,
   убедиться, что нет BSOD/hang. Это отделит риск PEP-пути от риска DSDT.
2. **S1:** образ с `d2-zf0-ur20-lpi-S1.aml`, те же ключи, под kd. Проверить
   `IdleStates`, дать простой, смотреть `0x80750`/`0x15DB0` и `Sleep_*`.
3. **S2:** реальный cluster-L3 тест (`C4+D4` без DRIPS); полезен, если нужно
   отделить L3 collapse от system DRIPS. Если цель — сразу DRIPS, S2 можно
   пропустить, но тогда не будет ответа про D4/DRIPS-семантику.
4. **S3:** полный профиль MTP. Под kd — проверка входа/выхода; затем отдельная
   загрузка без kd (`bcdedit /debug off`) для `sleepstudy`/DRIPS.

Откат:

* **Образ:** загрузить прежний `Mu-elish-v8g-zf0-resi14-mem0-ur20.img`
  (sha1 `3c130a93…`) через APK/`fastboot boot`; UEFI не прошит, откат мгновенный.
  Если APK перезаписал `boot_b`, вернуть `boot_b` на `3c130a93` (это делает
  координатор, не агент).
* **PEP-ключи:** вернуть `EnableACPILPIPEP=0`, `DisableSystemLPM=1` в обоих ключах,
  перезагрузиться. **Не** ставить `EnableProcessorManagement=1` и **не** запускать
  `pep-params-restore.ps1`.
* **kd при зависании:** в `C:\kd\in.txt` записать одну строку `.reboot` (не через
  kdcmd с `;`), затем загрузить прежний образ. Если kd не отвечает — Power+Vol-
  в Android, оттуда прежний образ.
* **DSDT:** байт-в-байт вернуть `f2422b93…` (файл `d2-zf0-ur20-DSDT.aml` или
  `out\d2-zf0-ur20-lpi-base.aml`).

---

## 9. Сборка образа

`build_pepoff.sh` принимает:

```
build_pepoff.sh <имя> <DSDT.aml> [SSDT_ELSHGPU.aml]
```

* `<имя>` — суффикс образа `Mu-elish-<имя>.img`;
* `<DSDT.aml>` — наш S1/S2/S3;
* третий аргумент — SSDT. Если не передать, скрипт возьмёт
  `data/xe/elish-gpu/acpi/v8d-gpu/SSDT_ELSHGPU.aml` (v8d), что может изменить GPU.
  Для текущего образа `3c130a93` используется SSDT **resi14**
  (`data\xe\elish-gpu\next\step6\b3\SSDT_ELSHGPU.resi14.aml`, sha1 `c651f6cd…`) —
  его и надо передать третьим аргументом.

Пример для S1 (WSL; `\` — переносы для читаемости):

```bash
bash /mnt/c/elish-pc/data/xe/elish-gpu/next/build_pepoff.sh \
  v8g-lpi-S1 \
  /mnt/c/elish-pc/work/dev/dsdt-lpi/out/d2-zf0-ur20-lpi-S1.aml \
  /mnt/c/elish-pc/data/xe/elish-gpu/next/step6/b3/SSDT_ELSHGPU.resi14.aml
```

Скрипт:

* проверит, что не идёт другая сборка/apt;
* скопирует DSDT/SSDT в `~/Mu-Silicium/Silicium-ACPI/Platforms/Xiaomi/elish/`,
  при необходимости добавит `SSDT_ELSHGPU` в `AcpiTables.inf`;
* соберёт `python3 build_uefi.py -d elish`;
* восстановит дерево в конце (`trap restore EXIT`);
* положит образ в `data/xe/elish-gpu/next/img/Mu-elish-<имя>.img`;
* напечатает sha1 DSDT/SSDT, найденных в образе. **Проверить, что DSDT в образе —
  `03d7a10d…` (S1), `e07b71b7…` (S2) или `24e12712…` (S3)**, а SSDT — `c651f6cd…`.

Я образ не собирал (запрет задачи).

---

## 10. Что смотреть после загрузки

### 10.1. Event 55

```powershell
Get-WinEvent -FilterHashtable @{
  LogName='System'; ProviderName='Microsoft-Windows-Kernel-Processor-Power'; Id=55
} -MaxEvents 5 | Format-List TimeCreated, Message
```

Событие показывает, сколько `_LPI`-записей разобрано (обычно «4 state(s)»). Это **не**
список разрешённых состояний; после S1/S3 число может остаться 4. Критерий — не Event 55,
а `IdleStates` и фактические переходы.

Если провайдер в системе называется иначе, тот же фильтр без `ProviderName`:

```powershell
Get-WinEvent -FilterHashtable @{LogName='System'; Id=55} -MaxEvents 5 |
  Format-List TimeCreated, ProviderName, Message
```

### 10.2. kd: какие состояния реально включены

kd запускать до загрузки по RUNBOOK; после подключения — `.reload` и
`bc *; sxd ld; sxd ud; sxd iml`. Затем:

```text
dx -r2 ((nt!_KPRCB*)@$prcb)->PowerState.IdleStates
dx -r1 ((nt!_KPRCB*)@$prcb)->PowerState
!ppmidle
!ppmidleaccounting
!pep
!pdc
!idle
```

Ожидание для S1: `Count=4`, `State[0]` — WFI, `C2` disabled, `C3` enabled,
`C4` disabled. Для S3: `C4` enabled (и, возможно, `C3` — зависит от parent-семантики).
Если `IdleStates` не меняется, флаги не дошли/не разобраны; дальше искать причину
в fxppm/ACPI, а не в qcpep.

### 10.3. Точки останова qcpep

База: `lm m qcpep*` (имя модуля в примерах — `qcpep8250`; если оно другое,
подставить своё).

```text
bu qcpep8250+0x80750 ".echo LPI_PRE; r x0; dd @x0 L2; g"
bu qcpep8250+0x15db0 ".echo DRIPS_ENTER; kb; g"
bu qcpep8250+0x16050 ".echo DRIPS_EXIT; g"
```

* `0x80750` — `LPI_PRE_EXECUTE`. На входе `x0` — структура `{Status, Count, ids…}`.
  `Status = 0xC0000001` означает отказ pre-execute; тогда DRIPS не будет.
  Сам по себе hit `0x80750` не доказывает вход в DRIPS: он бывает и для WFI.
* `0x15DB0` — enter-callback `platform.DRIPS`; `kb` показывает, откуда пришли.
  Hit может быть и при попытке system LPM, а не при успешном collapse.
* `0x16050` — exit; парность с `0x15DB0` полезнее одиночного hit.
* Дополнительно (из предыдущего RE): `0x26A88` — mode-callback, `0x30B10` — сборка
  sleep AMC.

### 10.4. `Sleep_*` (AOSS/RPMh)

Если установлен `elishsleepst`:

```powershell
Get-ItemProperty HKLM:\SYSTEM\CurrentControlSet\Services\elishsleepst |
  Format-List Sleep_*
```

Ожидание: `Sleep_Err=0`, `Sleep_Valid=1`; `Sleep_apss_Valid=1` — APSS выполнял
cx-off; `Sleep_apss_LastMs > 0`; растут `Sleep_aosd_Count`, `Sleep_cxsd_Count`,
`Sleep_ddr_Count`. Если `Sleep_apss_Valid=0` при `Sleep_Err=0` — power-down не было
(не ошибка чтения). Если драйвера нет — не устанавливать в этом прогоне, использовать
`sleepstudy`.

### 10.5. `powercfg`

```powershell
powercfg /a
powercfg /requests
powercfg /sleepstudy
```

`/sleepstudy` — DRIPS/Low Power Phase/Non-DRIPS. Под kd DRIPS подавлен, поэтому
измерять только на загрузке без debug. `powercfg /requests` покажет активные
блокировки (дисплей, сеть, аудио), из-за которых состояние может не выбираться.

### 10.6. Критерии приёмки

* **S1:** загрузка без BSOD/hang; `IdleStates` показывает C3 enabled; после
  длительного простоя нет зависания и есть признаки входа в C3 (счётчики/`0x80750`
  со Status=0). `0x15DB0` для S1 не обязателен — system DRIPS не включён.
* **S2:** то же, плюс ответ на вопрос, появился ли C4/D4 при `DRIPS=0`. Если
  `IdleStates` не изменился — parent-флаг обязателен (по крайней мере для fxppm).
* **S3:** `0x15DB0`/`0x16050` парные, `Sleep_apss_Valid=1`, AOSS-счётчики растут,
  `sleepstudy` показывает DRIPS > 0, система просыпается. Если `0x80750` даёт
  `0xC0000001` — проблема в qcpep/LPI pre-execute, не в DSDT.

---

## 11. Что доказано, что гипотеза

| Утверждение | Статус | Основание |
|---|---|---|
| В активной таблице `C2/C3/C4/D2/D4/DRIPS` имеют `Flags=0` | **Факт** | AML-парсер, ASL `d2-zf0-ur20-DSDT.dsl` |
| В стоке/MTP 8250/8150/8350 флаги `1,0,1,1,0,1,1` | **Факт** | AML-парсер пяти таблиц |
| Родительские цепочки у всех таблиц одинаковые | **Факт** | AML-парсер |
| `C3` в MTP/стоке gated by `D2=0` | **Факт (по полям)**; следствие для ОС — гипотеза | `C3.Parent=1`, `D2.Flags=0` |
| Linux пропускает disabled parent | **Факт** | `processor_idle.c:1123-1162` |
| Windows/fxppm требует enabled parent | **Гипотеза** | поведение не проверено; S2 — проверка |
| C4/state 4 и cluster collapse поддержаны на SM8250 | **Факт для Linux** | `sm8250.dtsi` |
| PSCI state 3 (`0x40000003`) поддержан | **Неизвестно** | в DT его нет; только ACPI |
| qcpep имеет LPR `platform.DRIPS` и LPI-нотификации | **Факт (RE)** | RVA `0x15360/0x15DB0/0x16050`, таблица `0x187250` |
| В live-реестре LPI-путь выключен | **Факт (снимок 2026-11-06)** | `enum-pep.txt`, `svc-params.txt` |
| Флаги DSDT сами по себе дадут DRIPS | **Неверно при текущих ключах** | пока `EnableACPILPIPEP=0/DisableSystemLPM=1` |
| S1/S2/S3 не ломают загрузку | **Неизвестно** | не запускались |

---

## 12. Что требуется от человека

1. **Собрать образы** (я не собирал): команда в §9; для S1/S2/S3, с SSDT `resi14`.
2. **Подтвердить SSDT:** `SSDT_ELSHGPU.resi14.aml` sha1 `c651f6cd…` — та, что в
   текущем образе `3c130a93`. Если координатор использует другую — подставить её.
3. **Решить по qcpep-ключам:** по текущим данным, пока
   `EnableACPILPIPEP=0`/`DisableSystemLPM=1`, глубокие состояния не будут реально
   выбраны. Включать только под kd, EPM оставить 0,
   `pep-params-restore.ps1` не запускать. Нужно явное решение: делать шаг 0 отдельной
   загрузкой или совмещать с S1.
4. **Провести прогоны под kd** и прислать/сохранить:
   * `dx ...IdleStates`;
   * hits `0x80750`/`0x15DB0`/`0x16050` и `Status` на `0x80750`;
   * `Sleep_*` (если установлен `elishsleepst`) и `powercfg /sleepstudy`;
   * Event 55 — как справку, не как критерий.
5. **Сообщить, на каком варианте и в какой момент случился hang/BSOD** (сразу после
   загрузки, на первом idle, при пробуждении, при входе в Modern Standby). Это
   определяет, какой слой виноват: C3/state 3, C4/D4, DRIPS/qcpep или дисплей.
6. **Доступ/секреты не нужны** для подготовки файлов; для прогонов нужен ваш kd и
   планшет. Ничего не прошито, не подписано и не изменено на устройстве.
