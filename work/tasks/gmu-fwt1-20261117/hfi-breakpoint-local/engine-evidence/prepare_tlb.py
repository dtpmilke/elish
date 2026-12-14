from pathlib import Path
import sys
base = Path(__file__).resolve().parent
sys.path.insert(0,str(base/'python-libs'))
import comtypes.client
comtypes.client.gen_dir = str(base/'python-libs/comtypes/gen')
m = comtypes.client.GetModule(str(base/'dbgeng.tlb'))
print(m)
print(m.IDebugClient._iid_, m.IDebugControl._iid_)
