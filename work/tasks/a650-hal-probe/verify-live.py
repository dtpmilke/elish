from pathlib import Path
import hashlib,struct
from xml.etree import ElementTree as ET
from validate import decode,require,GUID
root=Path(__file__).resolve().parent
etl=(root/'probe.etl').read_bytes()
require(hashlib.sha256(etl).hexdigest()=='0305514b1c4a46329bd78f5a08bc603f8ddec86ea3a3c05af81a9d1e21a4043b','unexpected capture')
raw=[bytes.fromhex(n.text) for n in ET.parse(root/'events.xml').findall('.//{*}EventPayload')]
require(raw==[struct.pack('<7I',0,0,0,0,0xc0000002,0,0),bytes(4)],'raw mismatch')
doc=ET.parse(root/'trace-live.xml')
result=decode(ET.tostring(doc.getroot()))
require(result['status']=='unavailable' and result['summary']['Query']==0xc0000002,'expected query failure')
entries=[e for e in doc.findall('.//{*}Event') if e.find('./{*}System/{*}Provider').get('Guid','').lower().strip('{}')==GUID]
require([e.findtext('./{*}RenderingInfo/{*}Task') for e in entries]==['Summary','Complete'],'unexpected sequence')
try:
    decode(b'<Events>'+ET.tostring(entries[0])+b'</Events>')
except ValueError:
    pass
else:
    raise RuntimeError('accepted truncated capture')
print('PASS SHA256, raw payload, Summary + Complete, STATUS_NOT_IMPLEMENTED, missing Complete rejected')
