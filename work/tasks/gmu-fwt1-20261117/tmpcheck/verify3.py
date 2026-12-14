import struct
H = open(r"C:\elish-pc\work\runs\as6-H.bin","rb").read()
print("размер as6-H.bin:", hex(len(H)))
BASE = 0xffffbc017f804500
print("=== все qwords с ptr 0xffffbc017f80xxxx ===")
ptrs=[]
for off in range(0,len(H)-8,4):
    q = struct.unpack_from("<Q",H,off)[0]
    if 0xffffbc017f800000 <= q <= 0xffffbc017f90ffff:
        gmu = 0x10000000 + (q-BASE)
        ptrs.append((off,q,gmu))
        print(f"  H+{off:#06x}: host {q:#018x}  -> gmu {gmu:#011x}")
print(f"всего указателей в окне: {len(ptrs)}")
# разность соседних (проверка аффинности по нескольким парам)
print("=== смещения от базы ===")
ok=True
for off,q,gmu in ptrs:
    d=q-BASE
    if d<0 or d>0x100000: ok=False
    print(f"  H+{off:#06x}: off={d:#x} gmu_off={d:#x}")
# есть ли в H значения 0x1000xxxx рядом с указателями (пары)?
print("=== dwords 0x1000xxxx в H (контекст) ===")
for off in range(0,len(H)-4,4):
    v = struct.unpack_from("<I",H,off)[0]
    if 0x10000000 <= v <= 0x100fffff:
        print(f"  H+{off:#06x}: {v:#010x}")
