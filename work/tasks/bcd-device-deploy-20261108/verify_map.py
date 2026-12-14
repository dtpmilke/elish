from common import *
from pyfatfs.PyFatFS import PyFatFS
import struct
p=D/'before.img';assert hashfile(p)==OLD
fs=PyFatFS(str(p),read_only=True)
try:
    e=fs.fs.root_dir.get_entry('/efi/microsoft/boot/bcd')
    cs=list(fs.fs.get_cluster_chain(e.get_cluster()))
    with p.open('rb') as f:
        b=f.read(512);ss=struct.unpack_from('<H',b,11)[0];spc=b[13];reserved=struct.unpack_from('<H',b,14)[0];nf=b[16];fatlen=struct.unpack_from('<I',b,36)[0]
    mapping=[{'cluster':c,'offset':(reserved+nf*fatlen+(c-2)*spc)*ss,'length':ss*spc} for c in cs]
    assert mapping==json.loads((D.parent/'esp-rehearsal-20261108/mapping.json').read_text())
    assert mapping[0]['offset']==OFFSET and sum(x['length'] for x in mapping)==32768
    assert all(x['offset']==OFFSET+i*4096 for i,x in enumerate(mapping))
    data=fs.readbytes('/efi/microsoft/boot/bcd')
    assert data==(D.parent/'esp-readback-20261108/ESP-BCD').read_bytes()
    assert len(data)==32768
finally:fs.close()
(D/'original.bcd').write_bytes(data)
fixed=D.parent/'bcd-local-fix-20261108/BCD.fixed';assert hashfile(fixed)==FIXED
(D/'fixed.bcd').write_bytes(fixed.read_bytes())
r={'success':True,'mapping':mapping,'before_sha256':OLD,'fixed_sha256':FIXED,'original_sha256':hashfile(D/'original.bcd')}
(D/'fresh-map.json').write_text(json.dumps(r,indent=2),encoding='utf8');print(json.dumps(r,indent=2))
