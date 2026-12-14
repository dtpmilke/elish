"""Create an entirely invented ARM64 user minidump, containing no device data."""
from pathlib import Path
import struct as S
base=Path(__file__).resolve().parent
b=bytearray(32+5*12)
dirs=[]
def add(data):
    while len(b)%8: b.append(0)
    off=len(b); b.extend(data); return off
def stream(kind,data):
    off=add(data); dirs.append((kind,len(data),off)); return off
system=S.pack('<HHHBBIIIIIHH',12,0,0,1,1,10,0,26100,2,0,0,0)+bytes(24)
stream(7,system)
context=bytearray(912)
S.pack_into('<II',context,0,0x00400007,0)
S.pack_into('<QQ',context,256,0x300000,0x100000)
ctx=add(context)
thread=S.pack('<IIIIQ',0x1234,0,0x20,0,0x200000)+S.pack('<QII',0x300000,0,0)+S.pack('<II',len(context),ctx)
assert len(thread)==48
stream(3,S.pack('<I',1)+thread)
code=add(S.pack('<I',0xd503201f)*1024)
stream(5,S.pack('<I',1)+S.pack('<QII',0x100000,4096,code))
name='synthetic.exe'.encode('utf-16le')
nameoff=add(S.pack('<I',len(name))+name+b'\0\0')
module=S.pack('<QIIII',0x100000,4096,0,0,nameoff)+bytes(52+8+8+16)
assert len(module)==108
stream(4,S.pack('<I',1)+module)
exc=S.pack('<II',0x1234,0)+S.pack('<IIQQII',0x80000003,0,0,0x100000,0,0)+bytes(15*8)+S.pack('<II',len(context),ctx)
assert len(exc)==168
stream(6,exc)
S.pack_into('<IIIIIIQ',b,0,0x504d444d,0x0000a793,len(dirs),32,0,0,0)
for i,d in enumerate(dirs): S.pack_into('<III',b,32+i*12,*d)
out=base/'synthetic-arm64.dmp'; out.write_bytes(b)
print(out,len(b))
