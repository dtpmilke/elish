# Пометка слота b successful (проект, агент Sonnet 2026-11-05; НЕ реализовано, НЕ проверено)
- bootctl HAL 1.1 помечает только текущий слот (a) → для b нужна прямая правка GPT.
- Байт 6 атрибутов (entry+54; boot_a 9654, boot_b 12854 на /dev/block/sde, GPT sector 4096): prio 0x03, active 0x04 (бит50), retry 0x38, successful 0x40 (бит54), unbootable 0x80 (бит55). ГИПОТЕЗА по Qualcomm gpt-utils; согласуется с 0x7f (a) и 0x82 (b).
- Цель: boot_b byte6 = (old | 0x40) & ~0x80 (ожидаемо 0x7f).
- Пересчёт: EntriesCRC (hdr+88, crc32 по num*esz) и HeaderCRC (hdr+16, поле=0, 92 байта) у primary (LBA1, entries LBA2) и backup (hdr AlternateLBA hdr+32, entries по его +72).
- Реализация: Java в APK (java.util.zip.CRC32), чтение dd|base64 (как activeSlot()), запись через файл + dd seek conv=notrunc,fsync; порядок: backup entries → backup header → primary entries → primary header. До: assert обоих CRC, бэкап LBA0-7 и хвоста 8 секторов + sha1. После: read-back, diff ровно 1+1 байт, CRC. Сначала dry-run.
- Не проверено: поведение ABL при битом CRC; смотрит ли ABL только boot_*; останавливает ли successful декремент; SELinux на запись sde; crc32 в toybox.
- Риск: порча GPT LU sde → возможно только EDL. Только с явного разрешения пользователя.
