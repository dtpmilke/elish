import re,sys,glob
for f in glob.glob('/home/localuser/Mu-Silicium/Build/elishPkg/RELEASE_CLANGPDB/FV/Ffs/*BdsDxe/*.efi')+glob.glob('/home/localuser/Mu-Silicium/Build/elishPkg/RELEASE_CLANGPDB/AARCH64/MdeModulePkg/Universal/BdsDxe/BdsDxe/DEBUG/BdsDxe.efi'):
    d=open(f,'rb').read()
    m=[hex(x.start()) for x in re.finditer(rb'[\x80-\x9f]\x2c\x80\x52',d)]
    print(f.split('/')[-3:], len(d), 'movz#0x164 hits', len(m), m[:5], 'SOID' , d.count(b'DIOS'), d.count(b'SOID'))
