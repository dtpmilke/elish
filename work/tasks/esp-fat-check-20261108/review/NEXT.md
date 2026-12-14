# NEXT — состояние после подготовки плана (записи не было)

## Состояние
План деплоя и отката BCD готов (review/RESULT.md). `fsck.fat -n` по образу выполнен: exit=1, только dirty bit +
«boot sector differs from backup (65:01/00), mostly harmless»; образ не изменён (hash before=after). Вердикт: DIRTY_ONLY.
Устройство, образ, BCD, docs, доска не изменялись. Допусков на запись и на загрузку нет. Bootability не гарантируется.

## Что изменено
Создан/наполнен только `work/tasks/esp-fat-check-20261108/review/{RESULT.md,NEXT.md}`. check-fat.sh/py, fsck.*.txt не правились.

## Блокеры до деплоя
1. Свежий read-back живого BCD = ef029b6e…e460, LOG = 2e1705…a9ea, LOG1/2 пустые, BCD.pre-bootseq = 68c0e218…2840; расхождение → план недействителен.
2. Письменный выбор W1 (in-place 32768 Б, допускает dirty-bit) или W2 (BCD + BCD.fixed.LOG как BCD.LOG, только с учётом boot sector/backup).
3. Резерв pre-копий 4 файлов + SHA256SUMS в отдельном каталоге.
4. Разрешение A) на запись; отдельно позже B) на загрузку. Автофикс FAT (-a) — запрещён без отдельного разрешения.

## Откат
R1 → S0: BCD=ef029b6e…e460 + LOG=2e1705…a9ea (дефолт). R2 → S1: BCD=68c0e218…2840 без BootSequence (только clean + отдельное разрешение). R3 raw-restore 1 GiB — по умолчанию запрещён. Гейты: точные SHA256 и размеры после каждого шага.

## Следующий шаг
Координатор делает read-back, выбирает W1/W2, готовит pre-резерв, выдаёт A). Загрузка — отдельный этап с заранее готовым KD.

## Условия остановки
Любой hash mismatch; FAT-ошибки кроме dirty-bit / расхождение FAT-копий / обрыв цепочек; нет A)/B); serial/PARTNAME не те; обрыв adb или неизвестное состояние; попытка тронуть SYSTEM/StartOverride/raw-restore/автофикс.
