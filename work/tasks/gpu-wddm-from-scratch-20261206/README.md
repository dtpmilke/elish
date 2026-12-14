# A6xx WDDM bring-up

The default ARM64 build packages the A650 KMDOD prototype under
[display-only-arm64/package](display-only-arm64/package). Run
`validate-all.ps1` for direct DDI mock tests and ARM64/AMD64 builds.
The current ARM64 behavior and hardware boundary are recorded in
[display-only-arm64/RESULT.md](display-only-arm64/RESULT.md).

## Earlier render-only slice and AMD64 fixture

Изолированный офлайн-срез нового драйвера. `validate-all.ps1` запускает
host-тесты и собирает неподписанные пакеты ARM64 и AMD64.

Текущий код:

- `src/a6xx_hw.h` — portable контракт hardware core;
- `src/a6xx_hw.c` — профили A640/A650/A660/A690 и ring/fence model;
- `src/wddm_kmd.c` — WDDM `DriverEntry`, lifetime контекста и запрос device information;
- `src/a6xx_pnp.c` — общая модель жизненного цикла адаптера;
- `tests/test_a6xx_hw.c` — host-only regression test;
- `tests/run-tests.ps1` — x64 run + ARM64 core/WDDM compile-only проверки;
- `build-offline.ps1` — ARM64 или AMD64 .sys, INF, каталог и статическая проверка;
- `package-vm/` — AMD64 пакет с отдельным синтетическим ID;
- `validate-all.ps1` — единый запуск всех offline checks;
- `VALIDATION.md` — границы VM/device проверки.

Linux reference:

- `drivers/gpu/drm/msm/adreno/a6xx_catalog.c`;
- `drivers/gpu/drm/msm/adreno/a6xx_gpu.c`;
- `drivers/gpu/drm/msm/msm_gpu.c`;
- `drivers/gpu/drm/msm/msm_ringbuffer.c`.

KMD линкует A6xx core и общую PnP-модель. Успешный Start проверяется на
моках. Нативный Start ограничен discovery и возвращает ошибку до активации
адаптера. Статус и SHA-256 последних сборок приведены в `RESULT.md`.
