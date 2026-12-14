# NEXT — bcd-device-deploy-20261108

## Состояние
- RO review завершён: вердикт **PASS** с неустранимым powerloss-риском (см. review/RESULT.md).
- Android regular-file selftest: success (selftest.json), ESP нетронут.
- deploy.py проверен RO, гейты полные. Устройство НЕ записано: сейчас sda35 == OLD 858780c1...

## Изменено этой приёмкой
- Только review/RESULT.md (и этот NEXT.md). Скрипты/docs/доска не менялись, карточки не закрывались.

## Откат
- Не требуется (записи на устройство не было). Если после запуска writer — rollback встроен в write-bcd.sh (original.bcd, проверка ==OLD); после timeout — только RO-инспекция, повтор запрещён.

## Следующий шаг (координатор)
1. Подтвердить батарею и доступность устройства, затем однократно: `python deploy.py install-reviewed-bcd-no-reboot`.
2. При rc=0 проверить install-status.json (after_sha256==8ec57392..., changed_bytes, installed-BCD==FIXED).
3. Reboot/boot-тест — отдельная карточка, не в этом scope.

## Условия остановки
- timeout, rc!=0, ROLLBACK_BLOCKED_IDENTITY, attempt.json уже существует, hash sda35 != OLD перед запуском → STOP, никаких retry/reboot, RO-разбор.
