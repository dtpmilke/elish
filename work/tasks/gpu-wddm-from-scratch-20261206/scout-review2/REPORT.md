# Независимая повторная приёмка portable A6xx core

Дата: 2026-12-06. Проверены только локальные файлы задачи:
src/a6xx_hw.h, src/a6xx_hw.c, tests/test_a6xx_hw.c,
tests/run-tests.ps1 и предыдущий scout-review/REPORT.md.

К планшету ELISH_SERIAL, boot/BCD, подписи, DriverStore, живому KD и
WDK-установке обращений не было. src/ и исходные файлы tests/ не
редактировались; runner использовал предусмотренные build outputs
tests/test_a6xx_hw.exe и tests/a6xx_hw.arm64.obj.

## Итог

- tests/run-tests.ps1: PASS, exit code 0.
- S1 (переполнение ring до retire): PASS, исправлено.
- S2 bounds публичного ring state: PASS, исправлено.
- S2 A640 firmware и отдельный A660 register family: PASS по статической сверке.
- S3 fence range/monotonicity: PASS по текущей реализации.
- Остаточные severity 1–2: нет.
- Остаточные severity 3: 2 пункта покрытия/контракта; они не дают
  наблюдаемого OOB или повреждения command stream в проверенных сценариях.

## 1. Реальный тестовый прогон

Точная команда:

    pwsh -NoProfile -ExecutionPolicy Bypass -File 'C:\elish-pc\work\tasks\gpu-wddm-from-scratch-20261206\tests\run-tests.ps1'

Наблюдение:

    PASS: A6xx profile and ring tests
    offline-test: PASS (x64 run + ARM64 compile)

Результат: exit=0. Скрипт собрал и запустил x64 test executable, затем
успешно скомпилировал a6xx_hw.c для ARM64.

## 2. Проверка findings из scout-review

### S1 — переполнение ring до завершения fence

PASS / закрыто. В src/a6xx_hw.c:46-52 перед записью проверяются
used_words <= capacity и command_count <= capacity - used_words. После
первого submit пяти слов в ring ёмкостью 8 второй submit четырёх слов получает
-2 на tests/test_a6xx_hw.c:45, то есть до memcpy не доходит. Запись с
wrap-around разрешается только после a6xx_ring_retire, когда occupancy
обнулена (src/a6xx_hw.c:86-88).

Старое наблюдение из scout-review/REPORT.md:22-30 больше не воспроизводится.

### S2 — повреждённый или частично инициализированный публичный ring state

PASS / закрыто. A6xxRing остаётся публичной структурой (src/a6xx_hw.h:35-44),
но a6xx_ring_submit теперь до pointer arithmetic проверяет words != NULL,
capacity >= 2, write_pos < capacity, read_pos < capacity и
used_words <= capacity (src/a6xx_hw.c:46-50). Тесты реально проверяют
words == NULL и write_pos == capacity (tests/test_a6xx_hw.c:57-62), оба
случая дают -1.

Старое S2 bounds-наблюдение из scout-review/REPORT.md:32-40 больше не
воспроизводится.

### S2 — A640 firmware и A660 family mapping

PASS по статическому review. Текущие записи в src/a6xx_hw.c:6-10
соответствуют локальному upstream-сводному reference
scout-linux/REPORT.md:28-35,61-66:

- A640: a640_gmu.bin, a630_sqe.fw, a640_zap.mdt;
- A660: a660_gmu.bin, a660_sqe.fw, a660_zap.mdt и A6XX_REGFAMILY_A660.

Старые S2 findings из scout-review/REPORT.md:42-60 закрыты. При этом
регрессионное покрытие неполное: tests/test_a6xx_hw.c:15-29 не сравнивает
все три A640 firmware strings и не сравнивает все три A660 firmware strings.

### S3 — impossible completed value и fence monotonicity

PASS по текущему контракту. a6xx_fence_is_complete отклоняет
completed_fence > last_submitted_fence и fence > last_submitted_fence
(src/a6xx_hw.c:93-101). a6xx_ring_retire дополнительно хранит
completed_fence и отклоняет регрессию (src/a6xx_hw.c:81-85). Fence exhaustion
защищён отказом при next_fence == UINT64_MAX (src/a6xx_hw.c:54-55);
wrap-around не выполняется.

Таким образом, старый repro UINT64_MAX после одной submission теперь
возвращает false, а regressions через a6xx_ring_retire возвращают -2.
Старое S3 finding из scout-review/REPORT.md:62-70 закрыто.

## 3. Остаточные severity 3

1. Неполное runtime-покрытие публичных fence-инвариантов (severity 3).

   tests/test_a6xx_hw.c не содержит отдельных проверок для
   completed_fence > last_submitted_fence, regressions в retire,
   next_fence == UINT64_MAX, capacity == 2 и corrupted fence fields.
   Статические guards присутствуют, но их защита от регрессий тестом не
   закреплена.

2. Partial retire консервативно удерживает occupancy (severity 3).

   a6xx_ring_retire при completed_fence < last_submitted_fence обновляет
   timeline, но не уменьшает used_words и не двигает read_pos
   (src/a6xx_hw.c:85-89). Это безопасно для bounds и не даёт повторно занять
   слова, но может преждевременно вернуть -2 на новый submit после завершения
   только ранней submission. В публичном API не описано, что reclaim происходит
   только после последнего submitted fence; нужен отдельный контракт или
   per-submission accounting до расширения модели.

## Команды статического review

    rg -n -m 220 'ring|Ring|fence|capacity|used_words|read_pos|write_pos|retire|A640|A660|firmware' 'C:\elish-pc\work\tasks\gpu-wddm-from-scratch-20261206' -g '!src/*' -g '!tests/*'

Затем прочитаны целевые файлы целиком (каждый короче 200 строк):

    Get-Content 'C:\elish-pc\work\tasks\gpu-wddm-from-scratch-20261206\src\a6xx_hw.h'
    Get-Content 'C:\elish-pc\work\tasks\gpu-wddm-from-scratch-20261206\src\a6xx_hw.c'
    Get-Content 'C:\elish-pc\work\tasks\gpu-wddm-from-scratch-20261206\tests\test_a6xx_hw.c'
    Get-Content 'C:\elish-pc\work\tasks\gpu-wddm-from-scratch-20261206\scout-review\REPORT.md'

Финальный статус: локальные тесты PASS; S1–S3 закрыты; полная приёмка
условно PASS с двумя severity-3 замечаниями к тестовому покрытию и контракту
partial retire.
