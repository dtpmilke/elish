from pathlib import Path
import struct,hashlib,json,re
root=Path('work/tasks/gmu-fwt1-20261117/hfi1-capture').resolve()
out=root/'independent-recheck-20261118-r2'
b=(out/'invented-arm64.dmp').read_bytes()
n,dr=struct.unpack_from('<II',b,8)
regions=[]
for i in range(n):
    typ,size,rva=struct.unpack_from('<III',b,dr+12*i)
    if typ==5:
        count=struct.unpack_from('<I',b,rva)[0]
        for j in range(count): regions.append(struct.unpack_from('<QII',b,rva+4+16*j))
def read(addr,size):
    for start,length,offset in regions:
        if start<=addr and addr+size<=start+length:return b[offset+addr-start:offset+addr-start+size]
    raise ValueError(hex(addr))
spec=[('H',0xffff800000010000,0x1c00),('waiter',0xffff800000030000,0x38),('hfi-q118',0xffff800000050018,0x90),('hfi-q120obj',0xffff800000020120,0x100),('hfi-qdata',0xffff8000000500b0,0x3000),('gmu-log',0xffff800000060000,0x4000)]
rows=[]
for name,addr,size in spec:
    filename=f'hfi1-{name}.bin'; data=(out/filename).read_bytes(); expected=read(addr,size)
    copies=[out/'replay-archive'/filename,root/'engine-validation'/filename,root/'engine-validation-with-ack'/filename,root/'engine-validation-with-ack/replay-archive'/filename]
    row=dict(file=filename,bytes=len(data),expected_bytes=size,sha256=hashlib.sha256(data).hexdigest(),dump_sha256=hashlib.sha256(expected).hexdigest(),matches_dump=data==expected,copies={str(p.relative_to(root)):p.read_bytes()==data for p in copies})
    assert len(data)==size and row['matches_dump'] and all(row['copies'].values())
    rows.append(row)
r=json.loads((out/'result.json').read_text())
assert len(r['steps'])==9
for s in r['steps']:
    assert s['before_status']==s['after_status']==6 and s['hresult']=='0x00000000'
    assert s['raw'].splitlines().count(f'__KD_ACK_{s["ordinal"]:032x}_END__')==1
    assert '[HFI-U]' not in s['raw']
    assert not re.search(r'(?:^|;)\s*(?:g|gh|gn|p|t|gu)(?:\s|;|$)',s['command'])
audit=dict(status='PASS',steps=9,single_dump_session=True,execution_status_before_after_all=6,files=rows,dump_sha256=hashlib.sha256(b).hexdigest(),engine_sha256=r['engine_sha256'],limitation='Synthetic ARM64 minidump; direct DbgEng Execute. Sender envelopes and live continuity in parser replay are synthetic. No hardware access.')
(out/'independent-byte-audit.json').write_text(json.dumps(audit,indent=2)+'\n')
print(json.dumps(audit,indent=2))
