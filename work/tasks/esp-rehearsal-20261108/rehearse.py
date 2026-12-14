from pathlib import Path
import struct,hashlib,json,shutil,os
D=Path(__file__).resolve().parent;T=D.parent
src=T/'esp-readback-20261108/esp-sda35.img';dst=D/'ESP.disposable.img'
fixed=T/'bcd-local-fix-20261108/BCD.fixed';backup=T/'esp-readback-20261108/ESP-BCD'
EXPECTED='858780c1e479629e4872d482d1e4e68f8704b77805ff33d9c00dc66f6bfe59bb'
def sha(p):
    with p.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
assert not dst.exists(),'REFUSE OVERWRITE'
assert sha(src)==EXPECTED
new=fixed.read_bytes();old=backup.read_bytes()
assert hashlib.sha256(new).hexdigest()=='8ab37b34a5cff112f5b48b090d829c67486ff1da92a57b83c28f2623049d6c30'
assert hashlib.sha256(old).hexdigest()=='ef029b6e01c1c282bdbfc4ff52eda0f471731ffcb8450c75724577d7a2c4e460'
with src.open('rb') as f:
    b=f.read(4096);u16=lambda o:struct.unpack_from('<H',b,o)[0];u32=lambda o:struct.unpack_from('<I',b,o)[0]
    sector=u16(11);spc=b[13];reserved=u16(14);nfats=b[16];fatsz=u32(36);root=u32(44);cluster_size=sector*spc
    total=u32(32);nclusters=(total-reserved-nfats*fatsz)//spc
    f.seek(reserved*sector);fat=f.read(fatsz*sector)
    def offset(c):return (reserved+nfats*fatsz+(c-2)*spc)*sector
    def chain(c):
        seen=set();out=[]
        while c<0x0ffffff8:
            assert 2<=c<nclusters+2 and c not in seen,('INVALID CHAIN',c)
            seen.add(c);out.append(c);c=struct.unpack_from('<I',fat,c*4)[0]&0x0fffffff
        return out
    def read_chain(cs):
        data=bytearray()
        for c in cs:f.seek(offset(c));data.extend(f.read(cluster_size))
        return bytes(data)
    def entries(start):
        data=read_chain(chain(start));lfn={}
        for pos in range(0,len(data),32):
            e=data[pos:pos+32]
            if e[0]==0:break
            if e[0]==0xe5:lfn={};continue
            if e[11]==15:
                seq=e[0]&31
                if e[0]&64:lfn={}
                lfn[seq]=(e[1:11]+e[14:26]+e[28:32]).decode('utf-16le');continue
            short=e[:8].decode('ascii').rstrip();ext=e[8:11].decode('ascii').rstrip()
            name=''.join(lfn[k] for k in sorted(lfn)).split('\0')[0].rstrip('\uffff') if lfn else short+('.'+ext if ext else '')
            lfn={}
            yield {'name':name,'cluster':(struct.unpack_from('<H',e,20)[0]<<16)|struct.unpack_from('<H',e,26)[0],'size':struct.unpack_from('<I',e,28)[0],'attr':e[11]}
    current=root
    for component in ['efi','microsoft','boot','bcd']:
        matches=[e for e in entries(current) if e['name'].casefold()==component]
        assert len(matches)==1,(component,matches)
        entry=matches[0];current=entry['cluster']
        if component!='bcd':assert entry['attr']&16
    cs=chain(current);mapping=[{'cluster':c,'offset':offset(c),'length':cluster_size} for c in cs]
    assert entry['size']==len(old)==len(new)==len(cs)*cluster_size==32768
    assert read_chain(cs)==old,'MAPPED DATA NOT BACKUP'
assert shutil.disk_usage(D).free>src.stat().st_size+100000000
shutil.copyfile(src,dst);assert sha(dst)==EXPECTED
(D/'mapping.json').write_text(json.dumps(mapping,indent=2),encoding='utf8')
def write(data,limit=None):
    # Only the exclusive disposable FILE can be opened for writes.
    assert dst.name=='ESP.disposable.img' and dst.parent==D and dst!=src
    with dst.open('r+b',buffering=0) as f:
        remaining=len(data) if limit is None else limit;pos=0
        for m in mapping:
            n=min(m['length'],remaining)
            if not n:break
            f.seek(m['offset']);assert f.write(data[pos:pos+n])==n
            remaining-=n;pos+=n
        f.flush();os.fsync(f.fileno())
def read_bcd():
    with dst.open('rb') as f:
        out=bytearray()
        for m in mapping:f.seek(m['offset']);out.extend(f.read(m['length']))
        return bytes(out)
write(new);assert read_bcd()==new
# Check every byte outside mapped file extents, not merely its hash.
ranges=sorted((m['offset'],m['offset']+m['length']) for m in mapping)
changed=[]
with src.open('rb') as a,dst.open('rb') as z:
    pos=0
    while True:
        x=a.read(1048576);y=z.read(1048576)
        if not x:assert not y;break
        if x!=y:
            for i,(v,w) in enumerate(zip(x,y)):
                if v!=w:
                    absolute=pos+i;assert any(lo<=absolute<hi for lo,hi in ranges),absolute
                    changed.append(absolute)
        pos+=len(x)
assert changed
installed_hash=sha(dst)
write(old);assert sha(dst)==EXPECTED
# Simulate interrupted write through byte offset 12345, then recover S0.
write(new,12345);partial_hash=sha(dst)
assert partial_hash!=EXPECTED and read_bcd()!=new
write(old);assert sha(dst)==EXPECTED
assert sha(src)==EXPECTED
r={'success':True,'scope':'LOCAL disposable regular file ONLY, no device calls','source_sha256':EXPECTED,'installed_image_sha256':installed_hash,'changed_bytes':len(changed),'changed_bytes_only_within_bcd_chain':True,'mapping':mapping,'installed_bcd_sha256':hashlib.sha256(new).hexdigest(),'rollback_full_image_sha256':sha(dst),'partial_write_bytes':12345,'partial_image_sha256':partial_hash,'partial_write_rollback_exact':True,'source_unchanged':True,'limitations':['No live deploy method exercised','Old BCD logs untouched; bootloader replay behavior NOT tested','Dirty FAT markers and backup metadata intentionally unchanged','No proof of bootability or Android recovery availability']}
(D/'rehearsal.json').write_text(json.dumps(r,indent=2),encoding='utf8');print(json.dumps(r,indent=2))
