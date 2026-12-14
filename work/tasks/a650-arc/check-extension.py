from pathlib import Path
from configparser import ConfigParser
import hashlib
root=Path(__file__).resolve().parent
inf=(root/'extension-unsigned/ElishGpu0Extension.inf').read_text(encoding='ascii')
pnp=(root.parent/'a650-hal-probe/pnp.txt').read_bytes()
if hashlib.sha256(pnp).hexdigest()!='5760bb7856014904ec14d399c093f83b43fc50758692e8d83af4b2b2fba3a561':
    raise ValueError('PnP evidence changed')
hw=r'ACPI\VEN_QCOM&DEV_253A&SUBSYS_MTP08250&REV_0D1E'
if hw+'\\0' not in pnp.decode('utf-8-sig'): raise ValueError('missing GPU0 instance')
def valid(text):
    cfg=ConfigParser(interpolation=None,allow_no_value=True,delimiters=('=',))
    cfg.read_string(text)
    expected={
        'Install.NT':{'copyfiles':'DriverCopy'},
        'Install.NT.Services':{'addservice':'ElishGpu0Lower,0,LowerService'},
        'Install.NT.Filters':{'addfilter':'ElishGpu0Lower,,LowerPosition'},
        'LowerPosition':{'filterposition':'Lower'},
        'DriverCopy':{'elishgpu0lower.sys':None},
        'Models.NTarm64.10.0...26100':{'%devicedesc%':'Install,'+hw},
        'LowerService':{'displayname':'%DeviceDesc%','servicetype':'1','starttype':'3',
                        'errorcontrol':'1','servicebinary':r'%13%\ElishGpu0Lower.sys'}}
    allowed=set(expected)|{'Version','Manufacturer','SourceDisksNames','SourceDisksFiles','DestinationDirs','Strings'}
    return (set(cfg.sections())==allowed and cfg['Version']['class']=='Extension' and
            cfg['Version']['extensionid']=='{01a2709e-79a9-7b8b-93f7-13c69d68b624}' and
            all(dict(cfg[k])==v for k,v in expected.items()))
if not valid(inf): raise ValueError('bad extension')
for a,b in [('Class=Extension','Class=Display'),('Lower,0,','Lower,2,'),('Position=Lower','Position=Upper'),
            (hw,r'ROOT\ELISHA650RENDER'),('ElishGpu0Lower.sys','ElishA650Render.sys'),
            ('[Install.NT]','[Install.NT]\nAddReg=Other')]:
    if valid(inf.replace(a,b)): raise ValueError('bad variant accepted '+a)
print('PASS GPU0 extension only, no function service or miniport, 6 invalid variants rejected')
