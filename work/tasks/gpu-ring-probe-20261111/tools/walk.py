import subprocess,re,time,sys
LOG=r'C:\kd\out.log'
SEND=r'C:\elish-pc\tools\kd-v3\kd-send.ps1'
n=[0]
def kd(cmd,tag,wait=40):
    n[0]+=1
    t=f'{tag}{n[0]}'
    subprocess.run(['powershell','-NoProfile','-ExecutionPolicy','Bypass','-File',SEND,'-Command',f'.echo [{t}]; {cmd}; .echo [{t}END]','-Force','-KdDir','C:/kd','-TimeoutSeconds','60'],capture_output=True,text=True)
    end=time.time()+wait
    while time.time()<end:
        s=open(LOG,'rb').read()[-20000:].decode('utf-8','ignore').replace('\r','')
        i=s.rfind(f'[{t}]\n'); j=s.rfind(f'[{t}END]\n')
        if i>=0 and j>i: return s[i:j]
        time.sleep(1)
    return ''
def rd(pa,cnt=1):
    s=kd(f'!dq {pa:x} L{cnt*1}','W')
    q=[]
    for l in s.split('\n'):
        m=re.match(r'#([0-9a-f]+)\s+([0-9a-f`]+)\s+([0-9a-f`]+)',l)
        if m: q+= [int(m.group(2).replace('`',''),16),int(m.group(3).replace('`',''),16)]
    return q
root=int(sys.argv[1],16)
for va in [int(x,16) for x in sys.argv[2:]]:
    i1=(va>>30)&0x1ff; i2=(va>>21)&0x1ff; i3=(va>>12)&0x1ff
    e1=rd(root+i1*8 & ~0xf, 2); 
    v1=e1[(i1*8&0xf)//8] if e1 else None
    res=f'VA {va:#x}: L1[{i1}]={v1:#x}' if v1 is not None else f'VA {va:#x}: L1 read fail'
    if v1 and (v1&3)==3:
        t2=v1&0x0000fffffffff000
        e2=rd(t2+i2*8 & ~0xf,2); v2=e2[(i2*8&0xf)//8] if e2 else None
        res+=f' L2[{i2}]={v2:#x}' if v2 is not None else ' L2 fail'
        if v2 and (v2&3)==3:
            t3=v2&0x0000fffffffff000
            e3=rd(t3+i3*8 & ~0xf,2); v3=e3[(i3*8&0xf)//8] if e3 else None
            res+=f' L3[{i3}]={v3:#x}' if v3 is not None else ' L3 fail'
        elif v2: res+=' (block/invalid at L2)'
    elif v1 is not None: res+=' -> not a table (invalid/block)'
    print(res,flush=True)
