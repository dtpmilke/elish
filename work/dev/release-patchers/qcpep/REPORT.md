# REPORT.md — единый патчер qcpep8250 (release-patchers, 2026-11-17)

Скрипт: `work/dev/release-patchers/qcpep/patch_qcpep_chain.py` (только stdlib Python 3.13).
Выходы: `work/dev/release-patchers/qcpep/out/` (лог прогона — `out/run.log`).
Существующие файлы не менялись; эталоны и входы только читались. Устройство/сеть/подпись не использовались.
Персональных данных (серийники, MAC, IP, ключи) в скрипте/отчёте нет.

## Вывод

**Цепочка воспроизведена полностью от вендорского оригинала, все гейты совпали, приёмка пройдена.**
Финальный `out/qcpep8250-merged.unsigned.sys` побайтно равен эталону
`work/dev/qcpep-merged/qcpep8250-merged.unsigned.sys` (проверено `cmp` независимо от скрипта).

**Финальный sha1: `10aecd0d580ee6ab93134b881e1aac75ef2a6aeb`** (2 278 400 Б = 0x22C400, PE CheckSum 0x238bbf).

## Хеши по стадиям (ожидание == факт, все побайтно с эталонами)

| Стадия | Что | sha1 (ожидание = факт) | Эталон |
|---|---|---|---|
| вход | вендорский оригинал | `7a245f4608d1cc866b5ebdf6609661eac72db9d7` | data/xe/elish-pep/qcpep8250.orig.sys (2 286 176 Б, серт 0x22c400+0x1e60) |
| stage1 | P (19 RVA) + sm8250_fix_stage1.json (84) = 103 RVA-патча | `b2fb15c7d06c7b60a66a599ef6e12dc5e8b43c4c` | data/xe/elish-pep/qcpep8250.patched-st1.sys |
| base1216-adsponly | + sm8250_fix_gpu_d.json (124) = 227 RVA + adsp-only (5 правок) | `934de2582bf214202ec4ca6842ea58ccfeb346c1` | data/xe/elish-gpu/out/pep/qcpep8250.st1-gpud-adsponly.unsigned.sys |
| signed 1216D3CA (эталон, только сверка) | тело == телу base1216 (кроме CheckSum/Security-dir) | `1216d3ca2b8abaf065079c6f3cfb5e0f239ce965` | work/dev/qcpep-icb/qcpep8250.src.sys |
| 1216-body | снятие вендорского серта + CheckSum 0x236f47 | `75ede3776a61e833bcaea596bb07abd550a20559` | эталона нет (промежуточный, тело гейтовано выше) |
| v2a | icb3 (9 имён BCM) + GEM + QoS ret + B2 (12 правок), CheckSum 0x22f1e7 | `1ef5962ef7777283e4ac632ba4d18d2c23c24505` | work/dev/qcpep-icb/qcpep8250.icb3-b2.unsigned.sys (= d3-pep/qcpep8250.v2a.unsigned.sys) |
| lpi (побочный) | 1216-body + LPI, CheckSum 0x230920 | `99474ee8c5ef468904cb40d1c843a2576f54ddfa` | work/dev/qcpep-lpi/out/qcpep8250-lpi.unsigned.sys |
| **merged** | v2a + LPI, CheckSum 0x238bbf | **`10aecd0d580ee6ab93134b881e1aac75ef2a6aeb`** | work/dev/qcpep-merged/qcpep8250-merged.unsigned.sys |

Дополнительно: merged побайтно равен результату склейки по логике `qcpep-merged/merge.py`
(base[:0x22c400] + диффы ICB + диффы LPI, непересекающиеся) — сверено внутри скрипта.
Состав LPI: nop 0x215624 (b.eq→nop), 16 handler=0 в таблице 0x187250 (id 09,0A,0B,0C,0E,11,17,18,19,1A,1F,20,21,29,2A,2B)
+ их DIR64-релокации → ABSOLUTE, gate 0x80b54 (b.eq→b 0x80e00); KEEP 8 (0x01 + 0x22..0x28).
Все «было»-байты каждой правки гейтуются до записи; PE CheckSum пересчитывается вручную (stdlib).

## Открытый вопрос orig→1216D3CA — ЗАКРЫТ, воспроизводится от orig

Патчер вендор→1216D3CA найден — это конвейер этапа «d» из
`data/xe/elish-gpu/tools/gen_pep_gpu_stages.py` (STEP0_REPORT.md §8.3):
`patch_qcpep.py orig tmp sm8250_fix_stage1.json sm8250_fix_gpu_d.json` →
`patch_qcpep_adsp.py tmp dst --adsp-only` → osslsigncode (подпись, вне ТЗ).

-Unsigned-результат конвейера = `934de258` (в файле оставлен вендорский сертификат 0x1e60;
Security-dir не обнулён — «unsigned» в имени означает «до нашей подписи»).
- **Signed 1216D3CA = то же тело + тестовая Authenticode-подпись** (серт 0x8e0 вместо вендорского 0x1e60,
  обновлённые CheckSum и Size Security-dir). Побайтовая сверка префикса 0x22c400: различаются ровно
  4 байта заголовка (CheckSum 0x150..0x151 и Size 0x1a4..0x1a5) — код/данные идентичны.
- Сама подпись офлайн не воспроизводится (нет ключа/сертификата, подпись вне ТЗ) и **не нужна**:
  единый патчер снимает вендорский сертификат с воспроизведённого 934de258 и дальше работает с телом.
  Гейт существующим бинарём 1216D3CA как входом НЕ потребовался — цепочка стартует от orig.
  Эталон src1216.sys используется только для read-only сверки тела (sha1-гейт 1216d3ca + побайтно).

Состав базы (каталог S1-qcpep-power.md §1 подтверждён): GPUCC 0x02c9→0x03d9 и пр. — в sm8250_fix*.json;
0xff7f0 nop, 0xf5ccc ret0, 0x5c50 ret, 0x101e80 ret — в словаре P. «232 участка к вендору» из аудита =
227 RVA-патчей + 5 правок adsp-only (0x145938 ret→оригинал + 4 имени HWDRIPS: ComputeDSP/Modem/Sensors/
SecureProcessor → порча 1 символа, чтобы ZwOpenKey давал NOT_FOUND). Побайтных run-ов orig→934de258: 240
(многодвордные патчи дробятся на участки). 0x145938 (AOP load_state) в базе ОТСУТСТВУЕТ сознательно —
режим adsp-only; это совпадает с d3-pep REPORT §1.3.

## Расхождения

Нет. Все 6 sha1-гейтов и 5 побайтовых сверок с эталонами совпали с первого прогона; диффов к эталонам нет.
Негативный тест: 1 изменённый байт во входном orig → остановка на sha1-гейте входа (exit 1), без подгонки.
`--stop-at stage1|base1216|v2a|lpi` работает (проверено stage1).

## Что НЕ входило / открытые вопросы

1. **Подпись** (merged signed E5048729…, 1216D3CA, v2a signed ACB46D6F…) — не делается по ТЗ;
   воспроизводится только unsigned-цепочка. Подписанные эталоны не трогались.
2. Литеральный LPI-вариант без gate 0x80b54 (`qcpep8250-lpi-literal`, c526168d…) — боковой артефакт
   qcpep-lpi, в цепочку merged не входит (merged использует вариант С gate), не воспроизводился.
3. v2b/v2b-min/v2c (PLL-конфиги kona) — сняты с установки 05.11 (S1 §1), в цепочку не входят.
4. Памятный патч 0x145938 (AOP load_state→ret) в merged отсутствует (как и в установленном 1216D3CA/merged);
   если он когда-то накладывался в память отдельно — это вне файловой цепочки (в merged его нет, эталон подтверждает).
5. Проверка на устройстве (загрузка, state арбитра 2/4, BW-таблица GMU) — вне ТЗ, координатору.

## Запуск

```
cd C:/elish-pc/work/dev/release-patchers/qcpep
python patch_qcpep_chain.py                 # полная цепочка, выходы в out/
python patch_qcpep_chain.py --stop-at v2a   # частичный прогон
python patch_qcpep_chain.py --orig <путь> --out <каталог>
```

Входы по умолчанию: data/xe/elish-pep/qcpep8250.orig.sys + sm8250_fix_stage1.json,
data/xe/elish-gpu/pep/stages/sm8250_fix_gpu_d.json; эталоны — пути в REFS скрипта (все read-only).
