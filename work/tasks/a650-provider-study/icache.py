from trace import a,base,code
from struct import unpack_from
from hashlib import sha256
if not __debug__:raise RuntimeError('assertions required')
linux=(base.parents[1]/'dev/d6-gpu/a650_gmu.bin').read_bytes()
assert sha256(linux).hexdigest()=='df79fa8482fcc7587bb239b9c9e2b24bce4729893b990fe3f82b30da8175b01c'
def blocks(blob):
    pos=0
    while pos+16<=len(blob):
        addr,n,k,res=unpack_from('<4I',blob,pos)
        if n==0 and k in (1,7):yield addr,res,k
        pos+=16+n
    assert pos==len(blob), (pos,len(blob))
def show(row):return ' '.join(hex(v) for v in row)
print('Linux',len(linux),[show(row) for row in blocks(linux)])
for tag,tab,count,start,words in [(0x57,0x1bbf00,5,0x14fff0,0x65e2),(0x71,0x1bbeb0,4,0x171790,0x2893)]:
    regions=[unpack_from('<5I',a.get_data(tab+i*20,20)) for i in range(count)]
    image=a.get_data(start,words*4)
    print(hex(tag),sha256(image).hexdigest(),image==linux)
    for row in regions:print(show(row))
    for row in blocks(image):print('reservation',show(row))
    if tag!=0x71:continue
    assert image==linux
    assert regions[2:]==[(0x4000,0x3ff000,1,0,0),(0x60000000,0x8000000,1,2,0)]
    # 2bbd28 scales the row length by four, unlike reservation sizes in bytes.
    ends=[va+4*size for va,size,*_ in regions]
    assert ends==[0x4000,0x10008000,0x1000000,0x80000000]
    print('Exclusive ends (DWORD lengths)',show(ends))
    cached=[(x,n) for x,n,k in blocks(image) if 0x4000<=x<0x1000000 and k==1]
    assert cached==[(0x4000,0x8000),(0x144000,0x13000),(0x157000,0x9000)]
    assert sum(n for x,n in cached)==0x24000
    pos=0
    while pos<len(image):
        x,n,k,r=unpack_from('<4I',image,pos)
        if n:
            print('payload',hex(x),hex(n))
            if 0x4000<=x<0x1000000: assert any(x>=lo and x+n<=lo+size for lo,size in cached)
        pos+=16+n
for pc,op in {0x2bbd24:'ldr w8, [x19, #4]',0x2bbd28:'add w9, w9, w8, lsl #2',
 0x2bbd30:'b.lo #0x2bbd60',0x29b6e0:'mov x2, #0x20000000',
 0x2bbc10:'adrp x9, #0x1bb000',0x2bbc14:'add x26, x9, #0xeb0',
 0x2bbc18:'adrp x10, #0x171000',0x2bbc1c:'add x22, x10, #0x790',0x2bbc24:'mov w23, #0x2893',
 0x2bbd98:'ldr w12, [x25, #0xc]',0x2bbd9c:'mov w9, #0x1f',0x2bbdac:'str w9, [x20, #0x40]',
 0x2bbdb4:'ldr w8, [x19, #0xc]',0x2bbdb8:'add x8, x8, #0x2ab',0x2bbdbc:'ldr x9, [x21, x8, lsl #3]',
 0x2bbdc4:'str x1, [x20, #0x48]',0x2bbddc:'ldr x19, [x21, #0x228]',0x2bbdf8:'blr x19',
 0x279448:'tbz w12, #4, #0x279458',0x279450:'bl #0x2aaff0',0x2ab0c4:'ldr x19, [x9, #0x78]'}.items():
    ins,=code(a,pc,pc+4)
    assert ins.mnemonic+' '+ins.op_str==op,hex(pc)
assert 0x2ab*8==0x1558 and (0x2ab+2)*8==0x1568
print('PASS p2j 71 image identical, 144 KiB cached, 0x1f fixed VA, H+1558 cached and H+1568 dummy')

