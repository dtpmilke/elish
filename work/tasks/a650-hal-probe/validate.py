"""Verify the reviewed PE pair or decode one provider's exported Event XML."""
import sys, hashlib, struct, json
from pathlib import Path
from xml.etree import ElementTree as ET

BASE = Path(__file__).resolve().parent
GUID = 'd287ef34-725a-48d0-a175-63bd5292e803'
def require(ok, reason):
    if not ok:
        raise ValueError(reason)

def image(path, digest, signed):
    b = path.read_bytes()
    require(hashlib.sha256(b).hexdigest() == digest, 'wrong image')
    pe = struct.unpack_from('<I', b, 60)[0]
    machine, count = struct.unpack_from('<HH', b, pe + 4)
    require(machine == 0xaa64 and b[pe:pe+4]==b'PE\0\0', 'not ARM64')
    opt = pe+24
    require(struct.unpack_from('<H', b, opt)[0]==0x20b, 'not PE32+')
    pos, size = struct.unpack_from('<II', b, opt+112+32)
    require((pos>0 and size>0 and pos+size==len(b)) if signed else (pos==size==0), 'certificate directory')
    table = opt+struct.unpack_from('<H', b, pe+20)[0]
    result=[]
    for i in range(count):
        off = table+i*40
        n,p=struct.unpack_from('<II',b,off+16)
        require(p+n<=len(b), 'bad section')
        result.append((b[off:off+40], b[p:p+n]))
    return result

def decode(xml):
    rows=[]
    for e in ET.fromstring(xml).findall('.//{*}Event'):
        provider=e.find('./{*}System/{*}Provider')
        if provider is None or provider.get('Guid','').lower().strip('{}')!=GUID:
            continue
        row={}
        for d in e.findall('./{*}EventData/{*}Data'):
            name=d.get('Name')
            require(name and name not in row,'duplicate field')
            row[name]=int(d.text,0)
            require(0<=row[name]<=0xffffffff,'bad value')
        rows.append(row)
    require(len(rows)>=2,'incomplete trace')
    start,end=rows[0],rows[-1]
    require(set(start)=={'Gpu0','Mmu1','PepIcb','HalV2','Query','Bytes','Count'},'bad summary')
    count=start['Count']
    require(count<=256 and end=={'Count':count} and len(rows)==count+2,'incomplete or mixed runs')
    res=[]
    for i,r in enumerate(rows[1:-1]):
        require(set(r)=={'Index','Id'} and r['Index']==i,'lost or duplicated index')
        res.append(r['Id'])
    if start['Gpu0'] or start['HalV2'] or start['Query']:
        require(not res,'IDs on failed query')
        status='unavailable'
    else:
        require(start['Bytes']==count*4,'bad size')
        status='no_inputs' if not count else 'inputs_observed'
    return dict(status=status,ids=res,summary=start)

def test():
    a=image(BASE/'ElishHalProbe.sys','b3a45afbbda250ff40095c9ae0e99e2eef9731d12269782ab357173f244e2d42',False)
    b=image(BASE/'../../dev/signed/ElishHalProbe-20261213.sys','6777fc56b720ea7542b3c8c5a7a3200a2c61ee665739dba459721d6a684b70c3',True)
    require(a==b and len(a)>0,'PE sections differ')
    print('PASS identical PE sections',len(a))
    def fixture(*rows):
        return '<Events>'+''.join(f'<Event xmlns="urn:test"><System><Provider Guid="{GUID}"/></System><EventData>'+
            ''.join(f'<Data Name="{k}">{v}</Data>' for k,v in r.items())+'</EventData></Event>' for r in rows)+'</Events>'
    s=dict(Gpu0=0,Mmu1=0,PepIcb=0,HalV2=0,Query=0,Bytes=8,Count=2)
    x,y,z=dict(Index=0,Id=8),dict(Index=1,Id=20),dict(Count=2)
    require(decode(fixture(s,x,y,z))['ids']==[8,20],'inputs')
    empty=dict(s,Bytes=0,Count=0)
    require(decode(fixture(empty,dict(Count=0)))['status']=='no_inputs','empty')
    require(decode(fixture(dict(empty,Query='0xc00000bb'),dict(Count=0)))['status']=='unavailable','status')
    for case in [(s,x,y),(s,x,z),(s,x,x,z),(s,x,y,z,s,x,y,z),(dict(s,Bytes=5),x,y,z),(dict(s,Query=1),x,y,z)]:
        try: decode(fixture(*case))
        except ValueError: continue
        raise ValueError('bad trace accepted')
    print('PASS 9 synthetic ETW cases; no device result')
if __name__=='__main__':
    if sys.argv[1:]==['--test']: test()
    else: print(json.dumps(decode(Path(sys.argv[1]).read_bytes()),indent=2))
