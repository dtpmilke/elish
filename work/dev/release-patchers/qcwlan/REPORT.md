# qcwlan6800sc81 — единый патчер (п. 8 аудита, Wi-Fi)

Дата: 2026-11-17. Исполнитель: координатор (Qwen), офлайн, без устройства/подписи.

## Вывод

`patch_qcwlan.py` воспроизводит эталон unsigned-патча **побайтно**:
выход sha1 `a89170aa3c6b81816caee4f280735e40dc3063f8` == `data/xe/elish-wifi/qcw-patch/qcwlan6800sc81.sys`.

## Процедура и хеши по стадиям

| Стадия | sha1 |
|---|---|
| вход (вендорский WHQL 1.0.1760.20, `data/xe/elish-wifi/msupd/b5e721f8/qcwlan6800sc81.sys`, 2 831 128 Б) | `6f1f2f18eaebf69be6da7717ea1fbd7e482b0ce3` (гейт) |
| security directory обнулён + усечение до RVA 0x2ade00 (2 809 344 Б) | `8b0c6ad552062191d30fe1d84e392f6a8083b5c9` |
| код: 0x1417f0 a5→1c, 0x1417f3 35→14 (VA 0x1401423f0 cbnz→b) | `657457f7c1b89ae71b2787aca0449a28b4e71f78` |
| PE checksum пересчитан = 0x002b9056, выход | `a89170aa3c6b81816caee4f280735e40dc3063f8` (гейт + побайтная сверка с эталоном) |

Запуск приёмки:
`python patch_qcwlan.py --orig C:/elish-pc/data/xe/elish-wifi/msupd/b5e721f8/qcwlan6800sc81.sys --out out/qcwlan6800sc81.sys --ref C:/elish-pc/data/xe/elish-wifi/qcw-patch/qcwlan6800sc81.sys` → ПРИНЯТО.

## Уточнение к плану

План (§4) описывал правку как «2 байта + checksum». Фактический эталон дополнительно
снимает подпись: security directory (RVA 0x2ade00, размер 0x5518) обнуляется и файл
усекается на 21 784 Б. Пatcher воспроизводит это полностью; гейты strukturные
(RVA/размер блоба, блоб в конце файла) плюс sha1 входа/выхода.

## Открытые вопросы

Нет. Подписанный установленный вариант 0300fd24 (снимок 08.11) = этот unsigned + подпись;
подпись — отдельный шаг координатора/WSL, здесь не выполнялась.
