import re,sys
sym=[]
for l in open('C:/elish-pc/work/tasks/display-scout-20261114/wddm/dxgkrnl-ddi-symbols.txt',encoding='utf-8'):
    m=re.match(r'^(\S+)\t0x([0-9a-f]+)$',l.strip())
    if m and m.group(1).startswith(('ADAPTER_DISPLAY::','ADAPTER_DISPLAY_Ddi')): sym.append((m.group(1),int(m.group(2),16)))
want={'%x'%(0x1c0000000+a):n for n,a in sym}
D=open('C:/elish-pc/work/tasks/gpu-ring-probe-20261111/dxgk/bin/dxgkrnl.disasm.txt',encoding='utf-8',errors='replace')
res={};cur=None;cnt=0;prev=[]
for l in D:
    m=re.match(r'^([0-9a-f]{9,10}):\s+(.*)$',l)
    if not m: continue
    addr,ins=m.group(1),m.group(2).strip()
    if addr in want: cur=addr;cnt=0;res[cur]=[];prev=[]
    if cur:
        cnt+=1
        prev=(prev+[ins])[-4:]
        if ins.startswith('mov\tx15, x8'):
            for p in prev:
                mm=re.match(r'ldr\s+x8, \[x9, #0x([0-9a-f]+)\]',p)
                if mm: res[cur].append(int(mm.group(1),16))
        if cnt>700: cur=None
for a in sorted(res,key=lambda x:int(x,16)):
    print('%-65s %s'%(want[a],' '.join('%#x(tab%+#x)'%(x,x-0x140) for x in res[a])))
