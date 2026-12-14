import hashlib, struct
S = open("qcdxkm8250-s4a-p1y-fwt1.unsigned.sys","rb").read()
O = open(r"C:\elish-pc\work\dev\d6-gpu\a650_gmu.bin","rb").read()
P = open("a650_gmu.fwt1.bin","rb").read()
# копия2: сколько байтов совпадает с оригиналом от 0x14e3f0
A=0x14e3f0
n=0
while A+n<len(S) and n<len(O) and S[A+n]==O[n]: n+=1
print(f"совпадающий префикс копии2 от {A:#x} с a650_gmu.bin: {n:#x} байт")
print("первые 16B обеих копий:", S[A:A+16].hex(), "| ориг:", O[:16].hex())
# где расходятся и что там
print("копия2:", S[A+n:A+n+32].hex())
print("ориг  :", O[n:n+32].hex())
# есть ли длина/заголовок ресурса перед копиями (типично: tag+len)
for name,off in (("копия1",0x16fb90),("копия2",A)):
    print(f"--- {name} @{off:#x}: предшествующие 0x40 байт ---")
    print("   ", S[off-0x40:off].hex())
# конец копии2: ищем ненулевые границы
e=A
while e<len(S) and S[e]==O[e-A] if e-A<len(O) else False: e+=1
# искать ресурсные имена рядом: ASCII
import re
for m in re.finditer(rb"[ -~]{8,}", S[A-0x400:A+0x100]):
    print("ascii около копии2:", m.group()[:80])
for m in re.finditer(rb"[ -~]{8,}", S[0x16fb90-0x400:0x16fb90+0x100]):
    print("ascii около копии1:", m.group()[:80])
# совпадает ли копия2 с ПРОПАТЧЕННОЙ? нет ли там уже fwt1?
n2=0
while A+n2<len(S) and n2<len(P) and S[A+n2]==P[n2]: n2+=1
print(f"префикс копии2 сравнение с fwt1: {n2:#x}")
