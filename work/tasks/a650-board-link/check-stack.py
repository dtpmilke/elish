"""Audit offline package wiring and distinguish a missing provider from bad placement."""
from pathlib import Path
import hashlib,re,uuid,struct
here=Path(__file__).resolve().parent
lab=here/'gpu0-lab-unsigned'
build=here/'render-only-arm64'
out=build/'out'
def check(ok,msg):
    if not ok: raise ValueError(msg)
def sha(path): return hashlib.sha256(path.read_bytes()).hexdigest()
def read(path): return path.read_text(encoding='utf-8-sig')
pnp=here.parent/'a650-hal-probe/pnp.txt'
check(sha(pnp)=='5760bb7856014904ec14d399c093f83b43fc50758692e8d83af4b2b2fba3a561','archived PnP changed')
hwid=r'ACPI\VEN_QCOM&DEV_253A&SUBSYS_MTP08250&REV_0D1E'
check(hwid+'\\0' in read(pnp) and 'display.inf' in read(pnp),'missing device evidence')
def validate(text):
    sections={}
    for raw in text.splitlines():
        line=raw.split(';',1)[0].strip()
        if not line: continue
        if line.startswith('['):
            name=line.strip('[]').casefold()
            check(name not in sections,'duplicate section')
            sections[name]=[]
        else: sections[name].append(line.casefold())
    def exact(name,*expected):
        check(sorted(sections[name.casefold()])==sorted(x.casefold() for x in expected),name)
    exact('Models.NTarm64.10.0...26100','%DeviceDesc%=Install,'+hwid)
    exact('Install','CopyFiles=DriverCopy')
    exact('Install.Services','AddService=ElishA650Render,0x00000002,Service','AddService=ElishGpu0Lower,0,LowerService')
    exact('Install.Filters','AddFilter=ElishGpu0Lower,,LowerPosition')
    exact('LowerPosition','FilterPosition=Lower')
    exact('DriverCopy','ElishA650Render.sys','ElishGpu0Lower.sys','a650_gmu.bin','a650_sqe.fw')
    for sec,sys in [('service','elisha650render.sys'),('lowerservice','elishgpu0lower.sys')]:
        check('servicebinary=%13%\\'+sys in sections[sec] and 'starttype=3' in sections[sec],sec)
    check('catalogfile=elishgpu0lab.cat' in sections['version'],'catalog')
inf=read(lab/'ElishGpu0Lab.inf')
validate(inf)
for bad in [inf.replace(hwid,r'ROOT\ELISHA650RENDER'),inf.replace('FilterPosition=Lower','FilterPosition=Upper'),
            inf.replace('AddService=ElishGpu0Lower,0,','AddService=ElishGpu0Lower,2,'),
            inf.replace('ElishGpu0Lower.sys','ElishA650Render.sys')]:
    try:validate(bad)
    except ValueError:continue
    raise ValueError('invalid topology accepted')
check((lab/'ElishGpu0Lab.cat').stat().st_size>0,'catalog missing')
check(r'ROOT\ELISHA650RENDER' in read(build/'package/ElishA650Render.inf') and not (build/'package/ElishGpu0Lower.sys').exists(),'ROOT isolation')
print('PASS same ACPI GPU0 model and Lower filter, separate ROOT package, 4 malformed layouts rejected')
runtime=uuid.UUID('01a270b6-802d-7dc7-8b8a-3007d3a08c56')
header=read(here/'src/elish_gpu0.h')
check(re.search(r'#define\s+ELISH_GRANT_VERSION\s+5u\b',header),'grant version')
initializer=header.split('ElishGrantGuid',1)[1].split(';',1)[0]
grant=uuid.UUID(bytes_le=struct.pack('<IHH8B',*(int(x,16) for x in re.findall(r'0x[\da-fA-F]+',initializer))))
print('Grant v5 from header:',grant)
def image(name,guid,symbols):
    data=(lab/(name+'.sys')).read_bytes()
    pc=struct.unpack_from('<I',data,0x3c)[0]
    check(data[pc:pc+6]==b'PE\0\0\x64\xaa',name+' machine')
    check(guid.bytes_le in data,name+' query GUID')
    link=read(out/(name+'.map'))
    for sym in symbols: check(re.search(r'\s'+sym+r'\s',link),sym)
    return link
image('ElishA650Render',runtime,['ElishQueryRuntime','ElishOpenRenderPlatform'])
lower=image('ElishGpu0Lower',grant,['ElishAnswerRuntime','ElishGpu0Start','ElishConnectPlatformLocked'])
print('PASS miniport queries runtime and lower requests grant in ARM64 images')
archive=here.parent/'clean-install-20261206/driver-backup'
files=sorted(archive.rglob('*.sys'))
check(len(files)>0,'missing driver archive')
hits=[]
patterns=(grant.bytes_le,grant.bytes,str(grant).encode(),str(grant).encode('utf-16le'))
for path in files:
    data=path.read_bytes()
    if any(pattern in data for pattern in patterns[:2]) or any(pattern in data.lower() for pattern in patterns[2:]):
        hits.append(path.name)
print('Saved SYS files searched:',len(files),'grant literal candidates:',hits)
raw=uuid.UUID('01a270ba-ddc0-7b91-964b-e545e47059b1')
image('ElishGpu0Lower',raw,['ElishFetchBoardGrant','ElishBoardPnpLocked','ElishAnswerBoardGrant',
                          'ElishInitPtBoardLocked','ElishUnlinkBoard','ElishBoardDrainLocked'])
print('PASS ARM64 lower includes board PnP, grant, MMU1/PT and deferred release')
print('Saved SYS board input GUID candidates:',[p.name for p in files if raw.bytes_le in p.read_bytes()])
print('BLOCKED for hardware: no verified platform input owner. Offline checks only.')
