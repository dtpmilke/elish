"""Build a nonflashing lab boot image with one length-preserving AML edit."""
import gzip, hashlib, lzma, pathlib, runpy, struct, subprocess
P=pathlib.Path(__file__).resolve().parent
R=pathlib.Path(r'C:\elish-pc')
m=runpy.run_path(str(R/'work/tasks/a650-v07/uefi-power/check.py'))
source=m['IMAGE'].read_bytes()
fd, fv=m['images']()
pin=lambda b:hashlib.sha256(b).hexdigest()
u=lambda b,i:struct.unpack_from('<I',b,i)[0]
al=lambda n,p:(n+p-1)&-p
def sha1_id(v):
 h=hashlib.sha1()
 for b in v:
  h.update(b);h.update(struct.pack('<I',len(b)))
 return h.digest()+bytes(12)
def ffs_head_valid(h):
 return (sum(h[:24])-h[17]-h[23])%256==0
def read_outer(old):
 g=old.index(m['LZMA_GUID']); sect=g-4; start=sect+int.from_bytes(old[g+16:g+18],'little')
 end=sect+int.from_bytes(old[sect:sect+3],'little')
 fw=next(t for t in m['sections'](old) if t[2]<g<t[3])
 assert fw[3]==end and fw[4]==[(2,g,end)]
 return fw[2],sect,start,end
def mutate_acpi(img):
 old=(m['CAPTURE']/'live-SSD3.aml').read_bytes()
 assert pin(old)=='d06300e142a99124892a8a700102d9b77bb72c8c76de0109e5b7ac50874bda3e'
 assert img.count(old)==1
 at=img.index(old)
 assert any(n=='AcpiTables' and any(s==at and e==at+len(old) for _,s,e in pieces)
            for n,_,_,_,pieces in m['sections'](img))
 # Only move OR GAHB 1 into the existing success branch, preserving method size.
 clock=bytes.fromhex('7d 47 41 48 42 01 47 41 48 42')
 fail=bytes.fromhex('a0 15 93 7b 43 58 47 44 0c 00 00 00 80 00 00 70 0a 02 50 53 30 52')
 yes=bytes.fromhex('a1 07 70 01 50 53 30 52')
 original=clock+fail+yes
 changed=fail+bytes([0xa1,0x11])+clock+yes[2:]
 assert len(original)==len(changed) and old.count(original)==1
 pos=old.index(original)
 assert old.index(b'_PS0')<pos<old.index(b'_PS3',pos)
 new=bytearray(old.replace(original,changed))
 new[9]=0
 new[9]=(-sum(new))&255
 assert len(new)==len(old) and sum(new)%256==0
 assert old[36:pos]==new[36:pos] and old[pos+len(original):]==new[pos+len(changed):]
 return img[:at]+new+img[at+len(old):],bytes(new)
new_fv, table=mutate_acpi(fv)
start_file,sec,start,end=read_outer(fd)
assert fd[end:]==b'\xff'*(len(fd)-end)
assert ffs_head_valid(fd[start_file:start_file+24])
assert fd[start_file+19]==0 and fd[start_file+17]==0xaa
assert fd[start:start+5]==bytes.fromhex('5d00000001')
# Known-size, no-end-marker encoding, matching EDK II's LZMA container.
import ctypes as C
class Options(C.Structure):
    _fields_=[('dictionary',C.c_uint32),('preset_dict',C.c_void_p)]+[
        (n,C.c_uint32) for n in ('preset_dict_size','lc','lp','pb','mode','nice','mf','depth',
        'ext_flags','ext_size_low','ext_size_high','r4','r5','r6','r7','r8','e1','e2','e3','e4')]+[
        ('rp1',C.c_void_p),('rp2',C.c_void_p)]
class Filter(C.Structure):
    _fields_=[('id',C.c_uint64),('options',C.c_void_p)]
assert C.sizeof(Options)==112 and Options.ext_flags.offset==48
lib=C.CDLL(r'C:\Program Files\Git\mingw64\bin\liblzma-5.dll')
lib.lzma_lzma_preset.argtypes=[C.POINTER(Options),C.c_uint32]
lib.lzma_lzma_preset.restype=C.c_uint8
lib.lzma_raw_buffer_encode.argtypes=[C.POINTER(Filter),C.c_void_p,C.c_char_p,C.c_size_t,
                                     C.c_void_p,C.POINTER(C.c_size_t),C.c_size_t]
lib.lzma_raw_buffer_encode.restype=C.c_int
opts=Options()
assert lib.lzma_lzma_preset(C.byref(opts),6)==0
opts.dictionary=1<<24
opts.ext_flags=0
assert (opts.lc,opts.lp,opts.pb)==(3,0,2)
chain=(Filter*2)(Filter(0x4000000000000002,C.addressof(opts)),Filter(2**64-1,None))
outbuf=C.create_string_buffer(len(new_fv)+65536)
used=C.c_size_t(0)
rc=lib.lzma_raw_buffer_encode(chain,None,new_fv,len(new_fv),outbuf,C.byref(used),len(outbuf))
assert rc==0, rc
stream=bytes.fromhex('5d00000001')+struct.pack('<Q',len(new_fv))+outbuf.raw[:used.value]
assert lzma.decompress(stream,format=lzma.FORMAT_ALONE)==new_fv
new_end=start+len(stream)
assert new_end<len(fd) and new_end-start_file<0xffffff
outfd=bytearray(fd[:start]+stream+b'\xff'*(len(fd)-new_end))
outfd[sec:sec+3]=(new_end-sec).to_bytes(3,'little')
outfd[start_file+20:start_file+23]=(new_end-start_file).to_bytes(3,'little')
outfd[start_file+16]=0
head=outfd[start_file:start_file+24]
outfd[start_file+16]=(-(sum(head)-head[17]-head[23]))&255
assert ffs_head_valid(outfd[start_file:start_file+24]) and outfd[:start_file]==fd[:start_file]
assert read_outer(bytes(outfd))==(start_file,sec,start,new_end)
page=u(source,36); kval=u(source,8); rlen=u(source,16)
assert (page,rlen,u(source,24),u(source,40))==(2048,5,0,1)
old_start=page+al(kval,page)
ram=source[old_start:old_start+rlen]
assert sha1_id([source[page:page+kval],ram,b'',b''])==source[576:608]
assert not any(source[page+kval:old_start]) and not any(source[old_start+rlen:])
k=gzip.compress(outfd,compresslevel=9,mtime=0)
header=bytearray(source[:page])
struct.pack_into('<I',header,8,len(k))
header[576:608]=sha1_id([k,ram,b'',b''])
image=header+k+bytes(al(len(k),page)-len(k))+source[old_start:]
assert gzip.decompress(image[page:page+u(image,8)])==outfd
actual=lzma.decompress(outfd[start:new_end],format=lzma.FORMAT_ALONE)
assert actual==new_fv and len(actual)==len(fv)
assert [(n,t,x,y) for n,t,x,y,_ in m['sections'](actual)]==[(n,t,x,y) for n,t,x,y,_ in m['sections'](fv)]
assert mutate_acpi(fv)[0]==actual
(P/'ELSHGPU-E190-minimal.aml').write_bytes(table)
(P/'Mu-elish-E190-mmu1-guard-OFFLINE.img').write_bytes(image)
print('PASS: only AHB branch changed within AML; identical inner FFS layout')
print('PASS: FFS checksums, nested round trip, Android header and ramdisk preserved')
print('IMAGE_SHA256='+pin(image))
print('AML_SHA256='+pin(table))



