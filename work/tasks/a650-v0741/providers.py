"""Historical QCDX snapshot only. Does not generate a runtime profile."""
from pathlib import Path
import hashlib
import re
import struct

root = Path(__file__).resolve().parent
dump = (root.parent / 'gpu-wddm-from-scratch-20261206/render-only-arm64'
        / 'qcpep-icb-ab/bugcheck-guarded-101-ffff8080a4492980.dmp')
rows = [r for r in (root / 'src/a650_power_identity.h').read_text().splitlines()
        if r.strip().startswith('{{0x')]
assert len(rows) == 12
with dump.open('rb') as stream:
    digest = hashlib.file_digest(stream, 'sha256').hexdigest()
    assert digest == '16e92cf5b05456c2aa402905fb0adc84db9875bc558ffe9da9d7be02c2ed5b91'
    print(digest)
    stream.seek(0xccba060)
    for index, row in enumerate(rows):
        record = stream.read(0x120)
        fields, name, tail = row.split('"')
        guid = struct.pack('<IHH8B', *(int(x, 16) for x in re.findall('0x[0-9a-f]+', fields)))
        assert struct.unpack_from('<I', record)[0] == index
        assert record[4:20] == guid and record[20:60].split(b'\0')[0] == name.encode()
        providers, pointer = struct.unpack_from('<IQ', record, 0xd4)
        assert (providers, pointer) == (0, 0)
        print(index, name, 'ProviderCount=0 Providers=NULL')
