p='02-cphy-sequence.txt'
s=open(p,encoding='utf-8').read()
a="P+0xB4 (TIMING_CTRL_0):= (bitclk_val < 80_000_000) ? 1 : 0   (0x14bc4, [sp+0x28]; жив. 0)"
b="P+0xB4 (TIMING_CTRL_0):= ([S6 struct+0x10] < 80_000_000) ? 1 : 0   ([S6 struct+0x10] = символьная скорость в Гц из S5; 0x14b64..0x14b7c, 0x14bc4; жив. 0)"
print(a in s)
s=s.replace(a,b)
a2="T4=HSExit(0x22=34), T5=HSZero(0x1A=26), T6=HSPrepare(8), T7=HSTrail(0x13=19), T8=HSRequest(4)"
b2=a2+"  [массив override: пары (флаг qword, значение dword), шаг 0x10; T4<-[x22+0x18], T5<-[x22+8], T6<-[x22+0x28], T7<-[x22+0x38], T8<-[x22+0x48]; без override считаются по float-формулам]"
print(a2 in s)
s=s.replace(a2,b2)
open(p,'w',encoding='utf-8').write(s)
