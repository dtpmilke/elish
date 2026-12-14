# BT: sha1-гейты входа/выхода (п. 8 аудита, Bluetooth)

Дата: 2026-11-17. Исполнитель: координатор (Qwen), офлайн, без устройства/подписи.

## Вывод

В `data/xe/elish-bt/qcuart-patch/patch_qcuart.py` и `data/xe/elish-bt/qca6390-patch/patch_qca6390.py`
добавлены гейты sha1 входа и выхода. Поведение не изменилось: воспроизведение до и после
правки даёт **побайтно одинаковые** выходы, совпадающие с эталонами.

## Гейты

| Скрипт | Вход (ожидается) | Выход (эталон) |
|---|---|---|
| patch_qcuart.py | `661d2d2a3b072e85538cba2504531787bce60a4b` (UART/qcuart8250.sys) | `9d95b1586a30279f1e8a3ddd8613e09ecc446662` (qcuart8250.p.sys) |
| patch_qca6390.py | `e14122ec0512f1a026d5e41905dafc101f8c05f9` (BTFMUART/qcbtfmuart8250.sys) | `bb4156cba1bed6b3a80660bca99a6849a35c1329` (out/qcbtfmuart8250.sys) |

Гейт входа срабатывает до любых правок; гейт выхода — до записи файла. Негативный тест:
patch_qcuart.py с входом qcbtfmuart8250.sys → отказ `sha1 входа … != …`, exit 1, файл не создан.

## Воспроизведение (до/после)

- до: `out-before/qcuart8250.p.sys` 9d95b158…, `out-before/qcbtfmuart8250.sys` bb4156cb…
- после: `out-after/…` — те же sha1; `cmp` обеих пар: идентично.
- Эталоны рядом со скриптами: qcuart8250.p.sys 9d95b158…, qca6390-patch/out/qcbtfmuart8250.sys bb4156cb… — совпали.
- Подписанные варианты (по C-отчёту): signed-16x 4701eed9…, signed-qca 6a17caed…; unsigned отличается только checksum+подпись.

## NVM/TLV-цепочка (контекст, скрипты НЕ менялись)

Хеши сверены по файлам:
- вендорский htnv20.bin `data/xe/elish-fw/bluetooth/image/htnv20.bin` = `c05e57f8740aa7e0215b533f920f34479b5a425d`
- итоговый crnv20.bin `data/xe/elish-bt/nvm-baud/crnv20.bin` = `9874090be85afda349a52fe42a2c5ab7646a2b49` (patch_ibs.py nvm 3000000 0 + patch_nvm.py: 0x48 11→0E, 0xCD 01→00)
- промежуточный nvm-patch/crnv20.bin = d8b80877…; вендорский BTFMUART/crnv20.bin = 15bae824… (в пакете signed/qcbtfmuart — негоден, см. C-отчёт)
- TLV `fw-qca6390/crbtfw20.tlv` = `88e1a04c9d8e5402e8539b92ed8a157aca2e4092` (= Android htbtfw20); BTFMUART/crbtfw20.tlv = a43292a9… (другой).

## Открытые вопросы

- Гейты в patch_ibs.py/patch_nvm.py не добавлялись (вне задачи §5; цепочка сверена хешами выше).
- П. 9 аудита (bt-d3, гипотеза ключа класса) — только планшет, координатору.
- BT на текущей базе не работает (отключён с 06.11); пакет signed/qcuart+qcbtfmuart для установки негоден — нужен согласованный пакет (C-отчёт).
