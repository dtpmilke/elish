# Решения

## 2026-12-06 — База A650, соседние ветки как diff

Берём A650 как целевую аппаратную базу. A640/A680 считаются отдельной
семьёй. A660/A690 близки к A650, но не сводятся к смене идентификатора:
в upstream Linux для A690 есть отдельный HWCG/protected-register профиль и
отдельные firmware-выборы.

## 2026-12-06 — Чистый hardware core

Первый код не копирует Linux DRM/KGSL и не включает Linux-заголовки. Он
фиксирует только проверяемые данные и безопасную модель ring/fence. Это
оставляет лицензионную и архитектурную границу между reference-кодом Linux и
будущим Windows KMD.

## 2026-12-06 — WDK отдельно

После отдельного разрешения установлены Visual Studio Build Tools 2022,
Windows SDK/WDK 10.0.26100 и VC ARM64 tools. WDDM entry points остаются в
отдельном `src/wddm_kmd.c`; host-test код с WDK headers не смешивается.

## 2026-12-06 — Partial retire остаётся консервативным

`a6xx_ring_retire` освобождает ring только после последнего submitted fence.
Это намеренно безопасный контракт первого среза: без per-submission accounting
он не пытается вычислять частичное освобождение и может временно удерживать
occupancy дольше необходимого.
## 2026-12-06 — Максимум offline до устройства

Сначала принимаем только воспроизводимый offline pipeline: ARM64 `.sys`
link, PE inspection, `/analyze`, `InfVerif`, `Inf2Cat`, `ApiValidator` и
portable tests. VM позже используется только для generic kernel lifecycle и
Verifier; Adreno MMIO/firmware/IRQ/DMA/TDR/scheduler требуют физического GPU.

## 2026-12-10 — Per-submission retire для защиты от зависания ring

Старое консервативное удержание всей очереди до последнего fence заменено на
bounded per-submission accounting (до 64 outstanding submissions). Retire
двигает `read_pos` и освобождает только завершённые записи, включая wrap.
Проверка fence использует уже подтверждённое устройством значение как нижнюю
границу, поэтому устаревший completion не может откатить видимый прогресс.
Это portable/offline изменение; синхронизация ISR/DPC, reset epoch и реальный
GPU submit остаются отдельным этапом.

## 2026-12-10 — GPU boot без Mass Storage

Для повторной загрузки GPU-базы выбран временный `fastboot boot` образ pep12c
с точным SHA-256, запускаемый из Android one-click launcher-ом. Старый bdfsid
launcher не использовать для GPU: предыдущий matched run дал REV_0D1E и
BasicDisplay. Постоянная UEFI/boot_b правка и AutoAdminLogon не включаются в
[redacted]
обходит PIN.
