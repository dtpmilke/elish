from pathlib import Path
import re, hashlib, sys
s=Path(sys.argv[1]).read_text(errors='replace')
b=s.split('\nICBCAP_CMD_DB\n')[1].split('\nICBCAP_DONE')[0]
raw=b''.join(bytes.fromhex(a+' '+b) for a,b in re.findall(r'^[0-9a-f]+\x60[0-9a-f]+\s+([0-9a-f ]{23})-([0-9a-f ]{23})',b,re.M|re.I))
assert len(raw)==4096 and hashlib.sha256(raw).hexdigest()=='e3ae3438165c528ea2b0e68b54af73feeeaad5884e1a0171d5f74975cba4daef'
Path(sys.argv[2]).write_bytes(raw)
