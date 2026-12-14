# -*- coding: utf-8 -*-
"""
gen_v2d.py — d3d-dispfloor: сборка qcpep8250.v2d.unsigned.sys поверх v2a.

Исправление (б) «не отправлять нулевой голос»:
  агрегат пути (FUN_130118, результат в [obj+0x20]) равен 0, когда по пути нет
  клиентов (дисплейный путь GOP/MDP не зарегистрирован как ICB-клиент) — тогда
  энкодеры BCM-голосов (FUN_133008 / FUN_1330f0) всё равно ставились в очередь
  и коммитились «нулевой голос» (valid=0) -> AOP снимает запрос HLOS -> полоса
  дисплейного пути падает (merцание). В коде УЖЕ есть проверка «агрегат==0 ->
  не вызывать энкодер» (используется для состояний вне 3/4, см. 0x130af0..0x130af4
  и 0x130b28..0x130b2c) — но ветка `b.ls` (состояние-3 <= 1, т.е. нормальные
  состояния 3/4) напрямую шла на вызов, минуя проверку.

  Патч: перенацелить обе условные ветки `b.ls` так, чтобы и для состояний 3/4
  выполнялась проверка «агрегат==0 -> пропустить энкодер» (оставить значения
  загрузчика/последний голос, как Linux до icc_sync_state). Сторож состояний
  (w21/w20 > 1 -> прежний пропуск) сохраняется: он остаётся на линейном
  падении после ветки.

  RVA 0x130ae4: b.ls 0x130af8 -> b.ls 0x130af0  (путь type-5, FUN_1330f0)
  RVA 0x130b1c: b.ls 0x130b30 -> b.ls 0x130b28  (путь type-3, FUN_133008)
  Обе инструкции 0x540000a9 -> 0x54000069 (imm19: 5 -> 3, cond=LS).
  Плюс пересчёт PE CheckSum (pefile.generate_checksum).
"""
import struct
import pefile

SRC = "qcpep8250.v2a.unsigned.sys"
DST = "qcpep8250.v2d.unsigned.sys"

# (RVA, было dword, стало dword, описание)
PATCHES = [
    (0x130AE4, 0x540000A9, 0x54000069,
     "type-5/FUN_1330f0: b.ls 0x130af8 -> b.ls 0x130af0 (через проверку agg==0)"),
    (0x130B1C, 0x540000A9, 0x54000069,
     "type-3/FUN_133008: b.ls 0x130b30 -> b.ls 0x130b28 (через проверку agg==0)"),
]


def main():
    data = bytearray(open(SRC, "rb").read())
    pe = pefile.PE(SRC, data=bytes(data))

    for rva, old, new, desc in PATCHES:
        off = pe.get_offset_from_rva(rva)
        cur = struct.unpack_from("<I", data, off)[0]
        assert cur == old, "RVA 0x%x: ожидалось 0x%08x, найдено 0x%08x" % (rva, old, cur)
        struct.pack_into("<I", data, off, new)
        print("патч RVA 0x%x (file 0x%x): 0x%08x -> 0x%08x  %s" % (rva, off, old, new, desc))

    # PE CheckSum (file-off 0x150)
    pe2 = pefile.PE(data=bytes(data))
    cs = pe2.generate_checksum()
    struct.pack_into("<I", data, 0x150, cs)
    print("PE CheckSum пересчитан: 0x%x (file-off 0x150)" % cs)

    open(DST, "wb").write(data)
    print("записан %s (%d байт)" % (DST, len(data)))


if __name__ == "__main__":
    main()
