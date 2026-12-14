from pathlib import Path
from pyfatfs.PyFatFS import PyFatFS
from Registry import Registry
import json,hashlib
D=Path(__file__).resolve().parent;R=D.parents[2]
image=D/'esp-sda35.img'
snap=json.loads((D/'snapshot.json').read_text())
assert hashlib.file_digest(image.open('rb'),'sha256').hexdigest()==snap['sha256']
def tree(k,p=''):
    out={p+'\\'+v.name():{'type':v.value_type(),'raw':v.raw_data().hex()} for v in k.values()}
    for s in k.subkeys():out.update(tree(s,p+'\\'+s.name()))
    return out
def hive(path):return tree(Registry.Registry(str(path)).root())
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
fs=PyFatFS(str(image),read_only=True)
try:
    folder='/efi/microsoft/boot'
    listing=fs.listdir(folder)
    (D/'boot-directory.json').write_text(json.dumps(listing,indent=2),encoding='utf8')
    extracted={}
    for name in listing:
        if name.upper()=='BCD' or name.upper().startswith('BCD.'):
            path=folder+'/'+name
            if not fs.isfile(path):continue
            p=D/('ESP-'+('BCD' if name.upper()=='BCD' else name))
            with p.open('xb') as out:out.write(fs.readbytes(path))
            extracted[name]={'path':str(p),'size':p.stat().st_size,'sha256':sha(p)}
finally:fs.close()
p=D/'ESP-BCD';current=hive(p)
bad=R/'work/runs/hive-20261108-afterboot/BCD';fixed=R/'work/tasks/bcd-local-fix-20261108/BCD.fixed'
x,y=hive(bad),hive(fixed)
diff=lambda a,b:[{'path':k,'esp':a.get(k),'other':b.get(k)} for k in sorted(a.keys()|b.keys()) if a.get(k)!=b.get(k)]
key='\\Objects\\{9dea862c-5cdd-4e70-acc1-f32b344d4795}\\Elements\\24000002\\Element'
r={'success':True,'image_sha256':snap['sha256'],'extracted':extracted,'esp_matches_previous_bad_bytes':sha(p)==sha(bad),'esp_matches_fixed_bytes':sha(p)==sha(fixed),'bootsequence':current.get(key),'diff_vs_previous_bad':diff(current,x),'diff_vs_fixed':diff(current,y),'scope':'local image parsed read-only, no further device operations'}
(D/'bcd-verification.json').write_text(json.dumps(r,indent=2),encoding='utf8');print(json.dumps(r,indent=2))
