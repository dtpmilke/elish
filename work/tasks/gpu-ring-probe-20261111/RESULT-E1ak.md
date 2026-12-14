# E1ak (2026-11-12 13:18–13:30) — UEFI dcvs1-resi14, preset-e1ak.kd (правка данных: индекс P-состояния [rec+0x40] -1→0 у записи GRAPHICS (rec+0x7c==1) на входе GetNodePerfData/GetAdapterPerfData; ctx из [QCR] x1)
- Формулы разведчика a5baf933 РАБОТАЮТ: [FIX-IDX] 164 раза, [FIXED] 163 (первый вход — Memory access error, ctx/таблица ещё не готовы), ctx-A-idx-arr-cnt прошли.
- BSOD 0x50 теперь только на qcdx+0x283f58 (функция 0x283e48, другая запись; её селектор — [rec+0x7c]!=0 или совпадение имени) — arg1 ffff8ef2dcd10538.
- E1al = правка для ВСЕХ записей узла (убрано условие 0x7c==1).
