"""Resolve the two arbiter routes from the same pinned qcpep as verify38."""
import verify38
from tree39 import b,cs,word,ptr,q,tree
from pathlib import Path
import json,hashlib
def string(off):
    assert 0<off<len(b)-64
    return b[off:off+64].split(b'\0')[0].decode('ascii')
def verify_ops(ops):
    for off,op in ops.items():
        i=next(cs.disasm(b[off:off+4],off))
        assert i.mnemonic+' '+i.op_str==op,(hex(off),i.mnemonic,i.op_str)
verify_ops({
0x13065c:'adrp x8, #0x1c5000',0x130660:'add x21, x8, #0xbc0',
0x130670:'ldr x1, [x20], #0x10',0x130674:'add x0, x22, #0xbb8',0x13067c:'cbz w0, #0x130874',
0x13087c:'ldr x22, [x9, x8]',0x130694:'str x22, [x8, #0xe88]',0x13085c:'mov x0, x22',
0x12ef3c:'bl #0x130628',0x12ef40:'mov x20, x0',0x12ef48:'ldr x0, [x20]',
0x12ef50:'adrp x8, #0x107000',0x12ef54:'add x8, x8, #0x4e0',0x12ef5c:'str x8, [x0, #8]',
0x12ef68:'adrp x8, #0x1c5000',0x12ef6c:'add x11, x8, #0xb70',0x12ef70:'mov x12, #0x48',
0x12ef74:'ldr x8, [x0, #0x38]',0x12ef80:'madd x9, x9, x12, x8',0x12ef84:'str x11, [x9, #0x18]',
0x12efa4:'bl #0x105ef8',0x1074e0:'ldr w0, [x0, #0x30]',0x1074e4:'ret ',
0x2095a8:'mov x8, #0x44',0x2095b4:'ldr x8, [x8, #0xa08]',0x2095bc:'add x8, x8, #0x40',
0x209930:'mov x8, #0x44',0x20993c:'ldr x8, [x8, #0xa00]',0x209944:'add x8, x8, #0x40',
0xa5c18:'adrp x8, #0x154000',0xa5c1c:'add x0, x8, #0x618',0xa5c20:'bl #0x103098',
0x12e944:'ldr w25, [x8, #8]',0x12ea1c:'orr x12, x9, x8, lsl #32',
0x12ea28:'ldr x10, [x9, w25, uxtw #3]',0x12ea2c:'ldr x11, [x10, #0x10]',
0x12ea38:'sub x9, x8, x12',0x12ea3c:'cbz x9, #0x12eae8',0x12eae8:'ldr x8, [x11, #8]',
0x12e854:'ldr w1, [x19, #0x80]',0x12e85c:'bl #0x1308a8',0x130b4c:'bl #0x133250',
0x1333b0:'bl #0x10dd18',0x133664:'bl #0x10cf40',0x12e8d8:'ldr w0, [x22, #8]'})
assert string(ptr(0x1c5bc0))==string(0x15cbb8)=='icb_info'
info=ptr(0x1c5bc8)
assert info==0x1a0840 and word(info+8)==2
res=ptr(ptr(info)+0x38)
assert string(0x154618)==string(ptr(res))=='/icb/arbiter'
assert ptr(0x1c5b70)==0x12e580 and ptr(0x1c5b90)==0x12e900
print('PASS node+8 = 1074e0 reads +30. Resource plugin 1c5b70 -> 12e580 -> 1308a8 -> 133250')
def identifier(table,index,name):
    row=ptr(table)+index*0x44
    assert string(row)==name
    return word(row+0x40)
master=identifier(0x183a08,29,'ICBID_MASTER_GFX3D')
slave=identifier(0x183a00,0,'ICBID_SLAVE_EBI1')
assert (master,slave)==(6,0)
key=master<<32|slave
def lookup(root,key):
    entries=list(tree(root))
    assert len(dict(entries))==len(entries)
    cur=root
    while cur>0:
        if q(cur)==key:
            assert dict(entries)[key]==ptr(cur+8)
            return ptr(cur+8)
        cur=ptr(cur+(16 if q(cur)>key else 24))
    assert key not in dict(entries)
    return None
for idx in range(2):
    domain=ptr(ptr(info+16)+8*idx)
    assert domain==ptr(ptr(res+idx*0x48+0x28))
    hit=lookup(ptr(domain+16),key)
    if idx==0:route=hit
    else:assert hit is None
assert route==0x1b0160 and word(route)==2
nodes=[ptr(ptr(route+8)+8*i) for i in range(4)]
names=[string(ptr(node)) for node in nodes]
assert names==['qnm_gpu','qns_llcc','llcc_mc','ebi']
assert [word(node+8) for node in nodes]==[6,243,180,0]
def groups(node):
    return [string(ptr(ptr(ptr(node+0x98)+8*i))) for i in range(word(node+0x90))]
assert groups(nodes[1])==['SH0'] and groups(nodes[3])==['MC0','ACV']
print('PASS 6:0 general only',hex(route),names,groups(nodes[1]),groups(nodes[3]))
raw=(Path(__file__).resolve().parent.parent/'gpu0-trial-20261213/end-to-end/pep-ddr-owner/elish-icb-topology.json').read_bytes()
assert hashlib.sha256(raw).hexdigest()=='5c496712fae9d47c33473339420553374ca681628111aca614c8acf841fde5df'
gpu=json.loads(raw)['routes']['gpu_ddr']
assert [s[4:].replace('-','_') for s in gpu['path']]==names
assert {(x[0],x[1]) for x in gpu['votes']}=={('apps_rsc',n) for n in groups(nodes[1])+groups(nodes[3])}
print('PASS independent topology match. Static route only, no live completion.')
