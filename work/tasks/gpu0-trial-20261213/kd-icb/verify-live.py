import re,struct,pathlib,hashlib
p=pathlib.Path(r'C:\elish-pc\work\tasks\gpu0-trial-20261213\kd-icb\console.log')
s=p.read_text(errors='replace')
assert re.search(r'^ICBCAP_INIT_RETURN\r?\nw0=00000000',s,re.M)
x=s.split('\nICBCAP_CMD_DB\n')[1].split('\nICBCAP_DONE')[0]
lines=re.findall(r'^([0-9a-f]+)\x60([0-9a-f]+)\s+([0-9a-f ]{23})-([0-9a-f ]{23})',x,re.M|re.I)
assert len(lines)==256,len(lines)
addrs=[int(a+b,16) for a,b,_,_ in lines]
assert addrs==list(range(addrs[0],addrs[0]+4096,16))
d=b''.join(bytes.fromhex(a+' '+b) for _,_,a,b in lines)
assert len(d)==4096 and d[:8].hex()=='01000000db30030c'
groups=[struct.unpack_from('<5H',d,8+i*16) for i in range(8)]
bc,=[(h,n) for sl,h,o,n,v in groups if sl==5]
h,n=bc
assert n==37
def items(data,off,count):
 return [(nm.rstrip(b'\0').decode(),addr) for nm,_,_,addr,sz,idx in (struct.unpack_from('<8sIIIHH',data,off+i*24) for i in range(count))]
live=items(d,0x90+h,n)
assert len(dict(live))==n
aop=pathlib.Path(r'C:\elish-pc\work\dev\d3d-dispfloor\aop_a.img').read_bytes()
assert hashlib.sha256(aop).hexdigest()=='e843bb9d60fdc6f7fc67da711c6733a7ba13076c32828a5a5c729ef1bee8e12e'
old=items(aop,0x1e4e0,37)
print('RUNTIME_BCM_ENTRIES',len(live),'EXACT_ARCHIVE_MATCH',live==old,'LIVE_SN14',[t for t in live if t[0]=='SN14'],'LIVE_SN15',[t for t in live if t[0]=='SN15'])
print('LIVE_SN11_SN12',[(n,hex(a)) for n,a in live if n in ('SN11','SN12')])
print('RUNTIME_CMDDB_FIRST_PAGE_SHA256',hashlib.sha256(d).hexdigest())
assert live==old and not {'SN14','SN15'} & dict(live).keys()
