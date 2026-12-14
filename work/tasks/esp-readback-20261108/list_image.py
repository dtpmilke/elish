from pathlib import Path
from pyfatfs.PyFatFS import PyFatFS
import json
D=Path(__file__).resolve().parent
fs=PyFatFS(str(D/'esp-sda35.img'),read_only=True)
try:
    listing=[]
    def walk(p,depth):
        for name in fs.listdir(p):
            path=p.rstrip('/')+'/'+name
            isdir=fs.isdir(path);listing.append({'path':path,'directory':isdir})
            if isdir and depth<4:walk(path,depth+1)
    walk('/',0)
    (D/'esp-tree.json').write_text(json.dumps(listing,indent=2),encoding='utf8')
    print(json.dumps(listing,indent=2))
finally:fs.close()
