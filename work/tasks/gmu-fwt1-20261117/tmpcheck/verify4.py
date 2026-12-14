import hashlib, struct
S = open("qcdxkm8250-s4a-p1y-fwt1.unsigned.sys","rb").read()
P = open("a650_gmu.fwt1.bin","rb").read()
O = open(r"C:\elish-pc\work\dev\d6-gpu\a650_gmu.bin","rb").read()
print("sys sha256:", hashlib.sha256(S).hexdigest())
print("sys size:", hex(len(S)))
OFF=0x16FB90
print("вставка по", hex(OFF), "совпадает с fwt1:", S[OFF:OFF+len(P)]==P)
diff=sys_d=None
# все отличия sys от p1x
import pathlib
X = open(r"C:\elish-pc\work\dev\p1x\qcdxkm8250-s4a-p1x.unsigned.sys","rb").read()
d=[i for i in range(len(X)) if X[i]!=S[i]]
print("diff p1x->p1y:", len(d), hex(min(d)), hex(max(d)), "== вставка:", min(d)==OFF and max(d)==OFF+len(P)-1)
# другие копии прошивки в sys: ищем первые 32 байта и сигнатуру deadbeef
sig = O[:32]
idx=[]; start=0
while True:
    i = S.find(sig, start)
    if i<0: break
    idx.append(i); start=i+1
print("вхождений заголовка fw (первые 32B):", [hex(i) for i in idx])
# хвост с deadbeef (file 0xa230 в fw)
tail = O[0xa230:0xa238]
idx2=[]; start=0
while True:
    i = S.find(tail, start)
    if i<0: break
    idx2.append(i); start=i+1
print("вхождений deadbeef-хвоста:", [hex(i) for i in idx2])
# заголовок перед прошивкой в sys
print("байты перед прошивкой sys[0x16fb40..0x16fb90]:", S[0x16fb40:0x16fb90].hex())
# есть ли после прошивки хвост/паддинг
print("байты после прошивки sys[0x16fb90+len..+0x40]:", S[OFF+len(P):OFF+len(P)+0x40].hex())
