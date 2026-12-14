# Независимый offline-review portable A6xx core

Дата: 2026-12-06. Область: `src/a6xx_hw.h`, `src/a6xx_hw.c`, `tests/test_a6xx_hw.c`, `tests/run-tests.ps1`.

## Итог

Реальный clang test не запустился из-за блокера среды, описанного ниже. Исходники `src/` и `tests/` не изменялись; к планшету, WDK installer, подписи, boot/BCD и KD обращений не было. Единственный созданный артефакт — этот отчёт.

## Проверки

1. `clang.exe` найден: LLVM/Clang `21.1.5`, target `x86_64-pc-windows-msvc`.
2. Воспроизведена команда runner с временным exe вне workspace:

   `clang -std=c11 -Wall -Wextra -Werror src/a6xx_hw.c tests/test_a6xx_hw.c -o <temp>`

   Результат: FAIL до компиляции translation units: `a6xx_hw.c:4:10: fatal error: 'string.h' file not found` и `test_a6xx_hw.c:3:10: fatal error: 'stdio.h' file not found`.
3. Отдельный минимальный link smoke с тем же clang также заблокирован: `LINK : fatal error LNK1104: ... "kernel32.lib"`. `clang-cl.exe` есть, но MSVC `cl.exe`, Windows SDK/WDK include и link libraries в проверенных путях отсутствуют. Поэтому `tests/run-tests.ps1` не может доказать запуск на этом хосте.
4. Для отделения проблем среды от синтаксиса исходник+тест были проверены через stdin с минимальными декларациями стандартной библиотеки: `-std=c11 -Wall -Wextra -Werror -fsyntax-only` — PASS без предупреждений. Дополнительный `-Weverything` завершился успешно и показал ожидаемые Clang 21 `-Wunsafe-buffer-usage` на pointer arithmetic в `a6xx_hw.c` (поиск профиля и две операции `memcpy`); это не входит в `-Wall/-Wextra`, но полезно как предупреждение для будущего hardening.

## Findings

1. **S1 — submit разрешает переполнение ring и затирает команды под незавершённым fence.**

   `repro`: после `a6xx_device_init(..., capacity=8)` submit 5 слов получает fence 1; до completion submit ещё 4 слова получает fence 2. Это ровно сценарий `tests/test_a6xx_hw.c:39-47`.

   `expected`: второй submit должен быть отклонён при отсутствии свободного места либо core должен иметь read/retire position, обновляемую по completed fence.

   `actual`: `src/a6xx_hw.c:48` ограничивает только размер одной команды (`command_count < capacity`), а `src/a6xx_hw.c:55-64` сразу пишет и выдаёт новый fence. При `write_pos=5` второй submit пишет в `storage[5..7]` и затем `storage[0]`, то есть затирает часть первой submission, пока fence 1 ещё не отмечен завершённым. В `A6xxRing` (`src/a6xx_hw.h:36-41`) нет occupancy/read/retire state. Сам тест закрепляет небезопасное поведение проверкой `storage[0] == 9`.

   `severity`: 1. Для будущего hardware submit это может превратить незавершённый command stream в повреждённый и привести к неверному исполнению или GPU hang.

2. **S2 — отсутствует защита bounds для повреждённого/частично инициализированного публичного ring state.**

   `repro`: передать в `a6xx_ring_submit` `A6xxDevice`, у которого `ring.capacity=4`, `ring.write_pos=4` или больше, либо `ring.words=NULL`; структура публична в `a6xx_hw.h:36-42`.

   `expected`: вернуть ошибку до pointer arithmetic и `memcpy`, проверив `ring.words != NULL`, `capacity >= 2` и `write_pos < capacity`.

   `actual`: `src/a6xx_hw.c:46-52` проверяет только аргументы функции и `command_count`; затем `src/a6xx_hw.c:55-62` вычисляет `capacity - write_pos`, делает `ring.words + write_pos` и `% ring.capacity`. При `write_pos >= capacity` возможен underflow/OOB; при `words=NULL` — запись через NULL. Это особенно опасно, поскольку `A6xxDevice` не opaque и его инварианты доступны вызывающему коду.

   `severity`: 2.

3. **S2 — профиль A640 выбирает неверные GMU/SQE firmware names.**

   `repro`: вызвать `a6xx_profile_for_gpu(A6XX_GPU_A640)` и сравнить поля `gmu_firmware`/`sqe_firmware` с локальным Linux reference.

   `expected`: для A640 reference указывает `a640_gmu.bin` и `a630_sqe.fw` (`data/share/drv/linux-ref/v6.6/drivers/gpu/drm/msm/adreno/adreno_device.c:393-401`).

   `actual`: `src/a6xx_hw.c:7` возвращает `qcom/a650_gmu.bin` и `qcom/a650_sqe.fw`. Текущий `test_profiles` не проверяет ни один из этих двух A640 firmware fields (`tests/test_a6xx_hw.c:15-29`), поэтому дефект проходит тест.

   `severity`: 2. Ошибка выбора firmware делает профиль непригодным для A640 bring-up даже при успешном host compile.

4. **S2 — A660 сведён к register family A650, хотя reference имеет отдельные A660 данные.**

   `repro`: получить профиль A660 и проверить `register_family`.

   `expected`: использовать отдельный `A6XX_REGFAMILY_A660` либо явно документировать/представить все отличия отдельными полями. Local reference содержит отдельные A660 firmware (`adreno_device.c:433-439`), HWCG (`a6xx_gpu.c:588`) и protected-register set (`a6xx_gpu.c:816-820`, выбор в `:916-920`).

   `actual`: `src/a6xx_hw.c:9` задаёт `A6XX_REGFAMILY_A650`; enum A660 существует в `src/a6xx_hw.h:19-24`, но нигде не используется. Тест (`tests/test_a6xx_hw.c:17-22`) закрепляет A650 mapping вместо проверки различий.

   `severity`: 2. Будущий адаптер, выбирающий register/protection behavior по этому полю, применит A650 policy к A660.

5. **S3 — fence query не защищает timeline от невозможного completed value и не моделирует monotonic state.**

   `repro`: после одной submission с fence 1 вызвать `a6xx_fence_is_complete(&device, UINT64_MAX, 1)` либо передать completed value больше `last_submitted_fence`.

   `expected`: контракт должен либо явно считать completed counter доверенным и документировать это, либо отклонять/помечать значение за пределами `[0, last_submitted_fence]`; для wrap-around должен быть определён отдельный unsigned-distance rule.

   `actual`: `src/a6xx_hw.c:72-74` проверяет только `fence != 0`, `fence <= last_submitted_fence`, затем возвращает `completed_fence >= fence`. Completed value нигде не хранится, поэтому monotonicity и wrap-around semantics нельзя проверить внутри core. Это не эксплуатационный crash при доверенном hardware counter, но контракт сейчас неявный.

   `severity`: 3.

## Coverage gaps

- `test_profiles` не проверяет A680 и не проверяет A640/A660 firmware fields.
- `test_ring` проверяет один wrap-around, но одновременно ожидает переполнение outstanding submissions; нет теста отказа именно по свободному месту.
- Нет тестов для `ring.words == NULL`, `write_pos >= capacity`, capacity 2, fence exhaustion и completed value вне submitted range.

## Acceptance status

`clang test`: **BLOCKED — host toolchain incomplete** (headers `string.h`/`stdio.h`, linker `kernel32.lib`).

Офлайн static syntax surrogate: `-Wall -Wextra -Werror` **PASS**; `-Weverything` **PASS с предупреждениями `-Wunsafe-buffer-usage`**, требующими отдельного решения после восстановления полноценного host SDK. Исправления намеренно не вносились.
