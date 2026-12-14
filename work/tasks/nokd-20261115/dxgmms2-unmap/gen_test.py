import sys
S='C:/Users/localuser/AppData/Local/Temp/claude/61877f75a4604995/94947bd1-c483-478d-b342-92cfb01c6602/scratchpad/t13/'
b13=open(S+'bu13-new.txt',encoding='utf-8').read().strip()
b13=b13[b13.index('"')+1:b13.rindex('"')]
assert b13.endswith('; g')
body=b13.replace('@x1+','@$t19+').replace('fffff780`00000008','7ffe0008')
assert '@x1' not in body
direct=body[:-3].replace('\\"','"')
L=[]
def setup(op=11,lvl=0,start=0x7,n=0x85,fl=1,pte_lo=0,va=0x2400407000):
    L.append('ed @$t19+0x1c 0n%d'%op)
    L.append('ed @$t19+0x28 0n%d'%lvl)
    L.append('eq @$t19+0x38 ffff3872`d2fd000')
    L.append('eq @$t19+0x48 @$t19+0x3000')
    L.append('ed @$t19+0x50 %x'%start)
    L.append('ed @$t19+0x54 %x'%n)
    L.append('ed @$t19+0x5c %x'%fl)
    L.append('eq @$t19+0x70 1badc0de')
    L.append('eq @$t19+0x88 %x'%va)
    L.append('eq @$t19+0x3000 %x 0'%pte_lo)
L.append('.echo [T0]')
L.append('.foreach /pS 5 (a { .dvalloc 0x10000 }) { r $t19 = a }')
L.append('r $t12 = 0; r $t14 = 0; r $t16 = 0; r $t18 = 0; r $t8 = 0')
cases=[('A1 expect [U]+[UK]+stack',dict()),
 ('A2 fl=3 (Initial) expect [U] only',dict(fl=3)),
 ('A3 fl=0 expect [U] only',dict(fl=0)),
 ('A4 valid PTE expect [U] only',dict(pte_lo=0x11)),
 ('A5 zone 0x29 expect [U] only',dict(va=0x2900407000)),
 ('A6 n=2 expect [U] only',dict(n=2)),
 ('A7 level 1 expect [U] only',dict(lvl=1)),
 ('A8 fl=9 (Repeat|64K) expect [U]+[UK]',dict(fl=9)),
 ('A9 fl=5 (Repeat|NotifyEviction) expect [U] only',dict(fl=5)),
 ('A10 op 12 expect nothing',dict(op=12))]
for name,kw in cases:
    L.append('.echo [%s]'%name.split()[0])
    L.append('.echo %s'%name)
    setup(**kw)
    L.append('r $t8')
    L.append(direct+'; .echo [%s-after]'%name.split()[0])
    L.append('r $t8')
L.append('.echo [CAP] $t8=399 -> one more stack, then none')
setup()
L.append('r $t8 = 0n399')
L.append(direct+'; .echo [CAP1-after]')
L.append(direct+'; .echo [CAP2-after]')
L.append('r $t8')
L.append('.echo [REAL] bp on ntdll!NtClose with escaped body')
setup()
L.append('r $t12 = 0; r $t14 = 0; r $t16 = 0; r $t8 = 0n298')
L.append('bp13 ntdll!NtClose "'+body+'"')
L.append('bl')
L.append('g')
L.append('.echo [REAL-after]')
L.append('r $t8; r $t16')
L.append('q')
open(S+'cmds.txt','w',encoding='ascii',newline='\r\n').write('\n'.join(L)+'\n')
print('lines',len(L),'max',max(len(x) for x in L))
