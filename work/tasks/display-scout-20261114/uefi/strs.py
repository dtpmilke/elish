from dx import *
import re,sys
pat=sys.argv[1].encode() if len(sys.argv)>1 else b'.'
for m in re.finditer(rb'[\x20-\x7e]{4,}',B):
    s=m.group()
    if re.search(pat,s,re.I): print(hex(m.start()),s.decode())
# wide
for m in re.finditer(rb'(?:[\x20-\x7e]\x00){4,}',B):
    s=m.group().decode('utf-16le')
    if re.search(pat,s.encode(),re.I): print('W',hex(m.start()),s)
