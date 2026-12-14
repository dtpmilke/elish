from pathlib import Path
import urllib.request,base64,hashlib,json
from concurrent.futures import ThreadPoolExecutor
root=Path('work/tasks/gmu-fwt1-20261117/native-wddm-review/afuc-source');root.mkdir(exist_ok=True)
urls=[('android-readme','https://android.googlesource.com/platform/external/mesa3d/+/refs/heads/main/src/freedreno/afuc/README.rst?format=TEXT'),('android-tree','https://android.googlesource.com/platform/external/mesa3d/+/refs/heads/main/src/freedreno/afuc/?format=JSON'),('mesa-readme','https://gitlab.freedesktop.org/mesa/mesa/-/raw/main/src/freedreno/afuc/README.rst'),('chromium-readme','https://chromium.googlesource.com/chromiumos/third_party/mesa/+/refs/heads/main/src/freedreno/afuc/README.rst?format=TEXT')]
def get(t):
 name,url=t
 try:
  b=urllib.request.urlopen(url,timeout=15).read();(root/name).write_bytes(b);return(name,len(b),hashlib.sha256(b).hexdigest())
 except Exception as e:return(name,str(e))
for v in ThreadPoolExecutor(4).map(get,urls):print(v)
