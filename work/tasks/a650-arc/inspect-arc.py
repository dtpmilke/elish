from pathlib import Path
import hashlib,struct,runpy,re,contextlib,io
here=Path(__file__).resolve().parent
with contextlib.redirect_stdout(io.StringIO()):
    v=runpy.run_path(str(here.parent/'gpu0-trial-20261213/icb-kona-profile/verify-profile.py'))
    control=runpy.run_path(str(here.parent/'a650-icb-match/guard.py'))
page=v['page']
for j in range(8):
    sl,off,aux,n,version=struct.unpack_from('<5H',page,8+16*j)
    print('section',sl,off,aux,n,version)
    if sl!=3:continue
    for i in range(n):
        nm,_,_,a,sz,k=struct.unpack_from('<8sIIIHH',page,144+off+24*i)
        print(nm,hex(a),sz,k,struct.unpack_from('<%dH'%(sz//2),page,144+aux+k))
f=(here.parents[1]/'runs/fwt4b-post-20261118-hfi-qdata.bin').read_bytes()
assert hashlib.sha256(f).hexdigest()=='d24a45f3e86f78b2635ff6ab99c151c373fbc2143088b0d3e0daa23a0802e6e6'
old=control['data'](control['q0']+640,59*4)
assert f[516:512+59*4]==old[4:]
words=struct.unpack('<59I',old)
print('Windows GX',[(words[i+2],hex(words[i])) for i in range(3,33,3)])
print('Windows CX',[(words[i+1],hex(words[i])) for i in range(51,57,2)])
d=v['d']
opp=d.split('gpu-opp-table_v2 {',1)[1].split('\n\t\t};',1)[0]
print('DT',[(int(f)//1000,int(l,0)) for f,l in re.findall(r'opp-(\d+) \{[^}]+?opp-microvolt = <(\w+)>',opp)])
assert __debug__
assert (here/'tests/board-reference.bin').read_bytes()[:4096]==page
levels={}
for i in range(22):
    nm,_,_,a,sz,k=struct.unpack_from('<8sIIIHH',page,144+24*i)
    if sz==32:
        levels[nm.rstrip(b'\0').decode()]=struct.unpack_from('<16H',page,144+528+k)
def vote(rail,corner):
    primary=levels[rail+'.lvl']
    p=next(i for i,x in enumerate(primary) if x>=corner)
    m=next(i for i,x in enumerate(levels['mx.lvl']) if x>=primary[p])
    return primary[p]*65536+m*256+p
gx=sorted((int(freq)//1000,int(level,0)) for freq,hz,level in re.findall(
    r'opp-(\d+) \{\s+opp-hz = <0x00 (\w+)>;\s+opp-microvolt = <(\w+)>;',opp) if int(freq)==int(hz,0))
gpu=d.split('qcom,kgsl-3d0@3d00000 {',1)[1].split('\n\t\t};',1)[0]
speed=gpu.split('qcom,gpu-pwrlevels-1 {',1)[1].split('\n\t\t\t\t};',1)[0]
assert 'operating-points-v2 = <0x340>' in gpu and 'phandle = <0x340>' in opp
assert 'qcom,speed-bin = <0x01>' in speed and 'qcom,initial-pwrlevel = <0x06>' in speed
assert sorted(int(x,0)//1000 for x in re.findall(r'qcom,gpu-freq = <(\w+)>;',speed))==[0]+[f for f,_ in gx]
assert len(gx)==7 and gx[0]==(305000,64)
assert set(words[5:33:3]) & {f for f,_ in gx}=={670000}
assert words[30]==0x1a0080a and vote('gfx',320)==0x1400608
new=[0x3b04,8,2]
for freq,level in [(0,0)]+gx:
    new.extend([vote('gfx',level),0xffffffff,freq])
new.extend([0]*(51-len(new)))
new.extend([0,0,vote('cx',48),200000,0,0,0,0])
source=(here/'tests/mock_platform_owner.h').read_text(encoding='utf-8-sig')
ref=source.split('const uint32_t ref[59]={',1)[1].split('};',1)[0]
expected=[int(s.strip().removesuffix('u'),0) for s in ref.replace('(seq<<20)|','').replace('UINT32_MAX','0xffffffff').split(',')]
assert new==expected
print('PASS 59 words from elish OPP, captured gfx/cx/mx ARC and SM8250 GMU 200 MHz')
print('GX kHz and votes',[(new[i+2],hex(new[i])) for i in range(3,27,3)])
for slot in [0xc0,0xc8]:
    cmd,ack,idx,bw=struct.unpack_from('<4I',f,4*slot)
    assert cmd&0xfffff==0x41e and ack==1 and bw in (1,255)
    print('Archived ID30 slot',hex(slot),'freq index',idx,'bw field',bw)
print('PASS board-reference first 4096 bytes identical to archived KD')
