import glob,hashlib
for f in glob.glob('/home/localuser/Mu-Silicium/Build/elishPkg/RELEASE_CLANGPDB/FV/Ffs/6D33944A*/*')+['/home/localuser/Mu-Silicium/Build/elishPkg/RELEASE_CLANGPDB/AARCH64/BdsDxe.efi']:
    try: d=open(f,'rb').read()
    except: continue
    print(f.split('/')[-1][:50], len(d), 'movz w8,#0x164:', d.count(bytes.fromhex('882c8052')), hashlib.sha1(d).hexdigest()[:8])
import os,time
for f in ['/home/localuser/Mu-Silicium/Mu-elish.img']:
    print(f, os.path.getsize(f), time.ctime(os.path.getmtime(f)))
