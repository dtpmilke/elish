from pathlib import Path
from urllib.request import urlopen
import hashlib,json,re
root=Path(__file__).parent/'references';root.mkdir(exist_ok=True)
urls={
'elish.dtsi':'https://raw.githubusercontent.com/torvalds/linux/master/arch/arm64/boot/dts/qcom/sm8250-xiaomi-elish-common.dtsi',
'cs35l41-readme.md':'https://raw.githubusercontent.com/map220v/cs35l41_win/main/README.md'
}
manifest=[]
for name,url in urls.items():
    path=root/name
    if path.exists():raise SystemExit('Refusing to overwrite '+str(path))
    try:
        with urlopen(url,timeout=25) as response:data=response.read()
    except Exception as exc:
        print(name,type(exc).__name__,str(exc));continue
    path.write_bytes(data)
    text=data.decode('utf-8')
    manifest.append({'url':url,'file':name,'sha256':hashlib.sha256(data).hexdigest()})
    print(name,'bytes',len(data))
    if name.endswith('dtsi'):
        labels=re.findall(r'^\s*(cs35l41_[a-z]+):',text,re.M)
        print('Amplifier labels:',labels,'count',len(labels))
        for marker in ['&q6afedai {','&sound {','cs35l41_tlh:']:
            i=text.find(marker)
            print(text[max(i,0):max(i,0)+2500] if i>=0 else 'Missing '+marker)
    else:print(text)
(root/'manifest.json').write_text(json.dumps(manifest,indent=2),encoding='utf-8')
