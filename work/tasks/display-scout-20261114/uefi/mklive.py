import re
L='C:/elish-pc/data/share/drv/linux-ref/xiaomi-elish-r-oss/techpack/display/'
def defs(path,prefix,exclude=()):
    d={}
    for l in open(path,errors='ignore'):
        m=re.match(r'#define\s+('+prefix+r'\w*)\s+\(?(0x[0-9A-Fa-f]+)\)?',l)
        if m and not any(e in m[1] for e in exclude): d[int(m[2],16)]=m[1]
    return d
phy=defs(L+'msm/dsi/dsi_phy_hw_v4_0.c','DSIPHY_CMN_')
pll=defs(L+'pll/dsi_pll_7nm.c','PLL_',exclude=('GLBL','MHZ'))
live={}
for l in open('C:/elish-pc/data/xe/elish-gpu/work/uefi-regs-20261103/sorted_nonzero.txt'):
    p=l.split()
    if len(p)==2 and not p[0]=='count': live[int(p[0],16)]=int(p[1],16)
out=[]
def row(off,addr,v,name): out.append('%-8s %-9s %08x  %s'%(off,'%x'%addr,v,name))
for n,(base,tag) in enumerate(((0xae94000,'DSI0'),(0xae96000,'DSI1'))):
    out.append('==== %s PHY (base %#x) — только ненулевые, источник: sorted_nonzero.txt (kd-дамп живой Windows 2026-11-03) ===='%(tag,base+0x400))
    for a in sorted(live):
        if base+0x400<=a<base+0x900:
            o=a-(base+0x400)
            nm=phy.get(o)
            if nm is None and 0x200<=o<0x400: nm='LNX(lane %d)+%#x'%((o-0x200)//0x80,(o-0x200)%0x80)
            row('PHY+%#x'%o,a,live[a],nm or '?')
    out.append('==== %s PLL (base %#x) ===='%(tag,base+0x900))
    for a in sorted(live):
        if base+0x900<=a<base+0xc00:
            o=a-(base+0x900)
            row('PLL+%#x'%o,a,live[a],pll.get(o,'?'))
    out.append('==== %s ctrl 0x000..0x1ff (dump не покрывает +0x200..) ===='%tag)
    for a in sorted(live):
        if base<=a<base+0x400: row('CTRL+%#x'%(a-base),a,live[a],'')
open('04-live-regs-dsi.txt','w',encoding='utf-8').write('\n'.join(out)+'\n')
print(len(out))
