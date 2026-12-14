from pathlib import Path
import struct,json,hashlib
D=Path(__file__).resolve().parent
p=D.parent/'esp-readback-20261108/esp-sda35.img'
with p.open('rb') as f:
    boot=f.read(4096);bps=struct.unpack_from('<H',boot,11)[0];spc=boot[13];reserved=struct.unpack_from('<H',boot,14)[0];nfats=boot[16];fatsz=struct.unpack_from('<I',boot,36)[0];backup=struct.unpack_from('<H',boot,50)[0];fsi=struct.unpack_from('<H',boot,48)[0]
    f.seek(backup*bps);back=f.read(bps)
    diffs=[{'offset':i,'primary':a,'backup':b} for i,(a,b) in enumerate(zip(boot,back)) if a!=b]
    fats=[]
    for i in range(nfats):f.seek((reserved+i*fatsz)*bps);fats.append(f.read(fatsz*bps))
    f.seek(fsi*bps);fsinfo=f.read(bps)
    f.seek((backup+fsi)*bps);fsinfo_backup=f.read(bps)
fat1=struct.unpack_from('<I',fats[0],4)[0]
r={'boot_sector_diff':diffs,'bytes_per_sector':bps,'sectors_per_cluster':spc,'fat_copies':nfats,'fat_sha256':[hashlib.sha256(v).hexdigest() for v in fats],'fat_copies_identical':len(set(fats))==1,'fat_entry_1_hex':hex(fat1),'fat_clean_shutdown_bit_set':bool(fat1&0x08000000),'fat_no_hard_error_bit_set':bool(fat1&0x04000000),'fsinfo_copies_identical':fsinfo==fsinfo_backup,'fsinfo_free_count':struct.unpack_from('<I',fsinfo,488)[0],'fsinfo_next_free':struct.unpack_from('<I',fsinfo,492)[0]}
total_sectors=struct.unpack_from('<I',boot,32)[0]
clusters=(total_sectors-reserved-nfats*fatsz)//spc
actual_free=sum((struct.unpack_from('<I',fats[0],i*4)[0]&0x0fffffff)==0 for i in range(2,clusters+2))
r['actual_free_clusters']=actual_free
r['fsinfo_backup_free_count']=struct.unpack_from('<I',fsinfo_backup,488)[0]
r['fsinfo_backup_next_free']=struct.unpack_from('<I',fsinfo_backup,492)[0]
r['fsinfo_byte_diff']=[{'offset':i,'primary':a,'backup':b} for i,(a,b) in enumerate(zip(fsinfo,fsinfo_backup)) if a!=b]
assert r['fsinfo_free_count']==actual_free
assert diffs==[{'offset':65,'primary':1,'backup':0}],diffs
assert r['fat_copies_identical']
(D/'raw-fat-verification.json').write_text(json.dumps(r,indent=2),encoding='utf8');print(json.dumps(r,indent=2))
