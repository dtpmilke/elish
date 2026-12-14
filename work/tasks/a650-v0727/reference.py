from pathlib import Path
import runpy,struct,hashlib
mod=runpy.run_path(str(Path('../gpu0-trial-20261213/end-to-end/a003-elish.py')))
mod['main']()
ref=mod['read_archive']()
db=mod['read_db']()
raw=mod['RUN'].read_bytes()
last=struct.unpack('<160I',raw[0xf80:4096]+raw[:512])
for off in (0x780,0xb80,0xf80):
    words=struct.unpack_from('<160I',raw[:4096]*2,off)
    print(hex(off),hex(words[0]),[i for i in range(1,160) if words[i]!=ref[i]][:20],raw[4096:].count(struct.pack('<III',0x10303,words[0],0)))
print('ddr', [tuple(hex(x) for x in ref[32+8*i:35+8*i]) for i in range(11)])
print([hex(x) for x in ref[0:32]])
print('start',list(map(hex,struct.unpack_from('<2I',raw,0xc4*4))))
print('metadata', [db[k] for k in ['SN11','CN0','SH0','MC0','ACV']])
import re
for offset in (0x780,0xb80,0xf80):
    words=struct.unpack_from('<160I',raw[:4096]*2,offset)
    assert words[1:]==ref[1:] and raw[4096:].count(struct.pack('<III',0x10303,words[0],0))==1
tag=mod['LOG'].read_text(errors='replace').split('\nICBCAP_CMD_DB\n')[1].split('\nICBCAP_DONE')[0]
page=b''.join(bytes.fromhex(a+' '+b) for a,b in re.findall(r'^[0-9a-f]+\x60[0-9a-f]+\s+([0-9a-f ]{23})-([0-9a-f ]{23})',tag,re.M|re.I))
mod['pin'](page,'e3ae3438165c528ea2b0e68b54af73feeeaad5884e1a0171d5f74975cba4daef')
data=page+b''.join(struct.pack('<160I',*mod['candidate'](ref,db,0x12c,mod['CnocPolicy'](mask))) for mask in range(4))
Path('tests/board-reference.bin').write_bytes(data)
print('PASS three archived ACKs and four board variants',hashlib.sha256(data).hexdigest())
