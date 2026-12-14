# RO review live-writer BCD — УСЛОВНЫЙ PASS

Дата: 2026-11-08. Ничего не исполнялось на устройстве (no adb/fastboot/ssh/kd/mount). Только локальное чтение и расчёты.

## Проверено (факты)

1. **Offset/seek/count.** common.py: OFFSET=7933952, BLOCK=1937, assert OFFSET%4096==0. write-bcd.sh: `dd bs=4096 seek=1937 count=8 conv=notrunc,fsync` → байты 7933952..7966719. fresh-map.json: 8 кластеров 1395..1402, offsets 7933952..7962624 по 4096; конец последнего кластера = 7966720 == конец dd-диапазона. Пересчёт подтверждён локально. 7966720 < 1073741824 (размер sda35). Точно.
2. **Data size.** fixed.bcd и original.bcd проверяются на 32768 байт (=8*4096) перед записью; total length mapping = 32768. Согласовано.
3. **Hash chain.** OLD=858780c1... совпадает с preflight.json sha256, fresh-map before_sha256, rehearsal source_sha256 и rollback_full_image_sha256. FIXED=8ab37b34... == fresh-map fixed_sha256 == rehearsal installed_bcd_sha256. ORIGINAL=ef029b6e... == fresh-map original_sha256. NEW=8ec57392... == rehearsal installed_image_sha256. Несоответствий нет.
4. **Scope guards.** root uid=0; ro.product.device=elish; -b /dev/block/sda35; PARTNAME=esp; size64=1073741824; getro=0; ESP не смонтирован в mountinfo self И init(pid1); battery >=50 (на момент preflight 100%); one-shot marker `write-attempted` через noclobber до любой записи; check_identity вызван дважды до записи и повторно внутри rollback.
5. **Error/rollback.** При любой ошибке dd/sync/hash-верификации — rollback: повторная check_identity, запись original.bcd тем же seek=1937 count=8 conv=notrunc,fsync, sync, sha256 устройства == OLD, exit 20 с маркером ROLLBACK_EXACT_NO_REBOOT. Раздельные коды выхода 20/31..35/0. Rehearsal (disposable 8MiB regular file): changed_bytes=1004 только внутри BCD-цепочки, partial write 12345 байт + rollback → образ восстановлен точно (rollback_full_image_sha256==OLD), source неизменён. toybox dd conv=notrunc,fsync подтверждён контекстом.
6. **Workflow.** TASK-WORKFLOW.md найден по фактическому пути C:/elish-pc/docs/TASK-WORKFLOW.md (в задании указан work/docs/ — расхождение пути, не влияет на writer). Карточные запреты соблюдены: RO-проверка, пишется только review/.

## Риски

- **Неустранимый powerloss/concurrency риск:** запись 32KiB на raw eMMC не атомарна. Потеря питания/зависание между dd и sync оставляет BCD частично записанным; rollback в скрипте в этом случае не выполнится (нет watchdog). Восстановление тогда только внешним вмешательством. Battery>=50% и fsync снижают, но не устраняют риск.
- Concurrency: маркер защищает от повторного запуска этого скрипта, но не от параллельных процессов Android, пишущих в sda35 (mount-guard проверяет mountinfo лишь в 2 namespace).
- Rehearsal — локальный regular file, не Android block device; live-поведение (кэш eMMC, page cache через /dev/block) на устройстве не упражнялось.
- Bootability не доказана (UEFI не проверялся, bcdedit локально значений не менял) — осознанно вне scope.

## Вердикт

**УСЛОВНЫЙ PASS.** Writer корректен по offset/size/hash/guards/rollback и согласован со свежим snapshot/hash/map. Запуск разрешать ТОЛЬКО после успешного Android selftest на disposable regular-file образе на устройстве (проверка toybox dd notrunc+fsync и readback в реальном окружении) и повторного подтверждения, что sha256 sda35 == 858780c1... непосредственно перед стартом.

## Addendum 2 — после Android selftest и RO-чтения deploy.py

- selftest.json: success=true; sh -n writer OK; roundtrip 8MiB regular file на устройстве: полная замена + откат теми же dd (seek=1937 count=8 bs=4096) и sha256 — точные (before==rollback); ESP устройства остался original (device_esp_still_original=true, partition_write_executed=false). Условие условного PASS выполнено.
- deploy.py (RO, не запускался): явный аргумент install-reviewed-bcd-no-reboot; гейты — success в preflight/fresh-map/selftest, наличие review/RESULT.md, отсутствие attempt.json (one-shot); перед вызовом: before.img==OLD, fixed.bcd==FIXED (включая источник), identity, remote sha256 sda35==OLD, удалённый write-bcd.sh hash==локальному; attempt.json пишется ДО запуска; timeout → UNKNOWN без retry/reboot; rc!=0 → STOP; успех: DEPLOY_OK_NO_REBOOT, повторная identity, full after-snapshot с тройной сверкой hash, побайтовое сравнение (только 32768 байт по OFFSET заменены), readback BCD==FIXED, install-status.json.
- Не блокеры: common.identity проверяет mount только в su mountinfo, но write-bcd.sh сам проверяет self+pid1 (major:minor из /sys/class/block/sda35/dev); battery/getro — только в writer. Timeout 240с адекватен (~1GiB sha256 + 32KiB dd).
- Неустранимый риск остаётся: powerloss между dd и sync → частичный BCD без автоматического rollback; батарея 100% + fsync смягчают, не устраняют. Concurrency: mount-guard проверяет лишь 2 namespace.

## Финальный вердикт

**PASS** (с зафиксированным неустранимым powerloss-риском). Writer и host-драйвер согласованы со свежим hash/map; все программируемые гейты присутствуют. Условие запуска: однократный `python deploy.py install-reviewed-bcd-no-reboot`; remote sha256 sda35==OLD проверяется самим deploy.py. После timeout/ошибки — никаких повторов и reboot, только RO-инспекция.
