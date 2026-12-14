import re,glob,os
root='/home/localuser/Mu-Silicium/Build/elishPkg/RELEASE_CLANGPDB'
pat_movz=re.compile(rb'[\x60-\x7f]\xea\x89\x52')      # movz wN,#0x4f53
pat_movk=re.compile(rb'[\x20-\x3f]\x89\xa8\x72')      # movk wN,#0x4449,lsl16
hits=[]
for dp,dn,fn in os.walk(root):
    for f in fn:
        if not f.endswith(('.efi','.pe32','.dll','.obj','.lib','.sec','.ffs','.raw')): continue
        p=os.path.join(dp,f)
        try: d=open(p,'rb').read()
        except: continue
        a=d.count(b'SOID'); b=len(pat_movz.findall(d)); c=len(pat_movk.findall(d))
        if a or (b and c): hits.append((p.replace(root,''),len(d),a,b,c))
for h in sorted(hits): print(h)
print('files with hits:',len(hits))
