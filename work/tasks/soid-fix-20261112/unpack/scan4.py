import os,re,hashlib
root='out_fv_70.bin'
pat_movz=re.compile(rb'[\x60-\x7f]\xea\x89\x52'); pat_movk=re.compile(rb'[\x20-\x3f]\x89\xa8\x72')
bds=None
for dp,dn,fn in os.walk(root):
    for f in fn:
        if f=='section1.pe' and '6d33944a' in dp:
            bds=os.path.join(dp,f)
        p=os.path.join(dp,f)
        if not f.endswith(('.pe','.te','.obj')): continue
        try: d=open(p,'rb').read()
        except: continue
        a=d.count(b'SOID'); b=len(pat_movz.findall(d)); c=len(pat_movk.findall(d))
        if a or (b and c): print('SOID-user:',p[-90:],len(d),a,b,c)
d=open(bds,'rb').read()
print('BdsDxe in image:',len(d),hashlib.sha1(d).hexdigest()[:8],'movz w8,#0x164 hits:',d.count(bytes.fromhex('882c8052')))
b=open('/home/localuser/Mu-Silicium/Build/elishPkg/RELEASE_CLANGPDB/FV/Ffs/6D33944A-EC75-4855-A54D-809C75241F6CBdsDxe/6D33944A-EC75-4855-A54D-809C75241F6CSEC2.1.pe32','rb').read() if os.path.exists('/home/localuser/Mu-Silicium/Build/elishPkg/RELEASE_CLANGPDB/FV/Ffs/6D33944A-EC75-4855-A54D-809C75241F6CBdsDxe/6D33944A-EC75-4855-A54D-809C75241F6CSEC2.1.pe32') else b''
print('built pe32:',len(b),hashlib.sha1(b).hexdigest()[:8], 'equal to image:', b==d)
