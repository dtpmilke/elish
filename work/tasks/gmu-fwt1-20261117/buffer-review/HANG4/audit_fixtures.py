"""Emit offline selector evidence from saved HANG1/HANG3 only. Never invokes a transport."""
from pathlib import Path
import json
from test_capture_ib_ram import m,H1,E1,R1,H3,E3,R3
out={'kind':'offline saved-file derivation, not a physical capture','captures':{}}
for name,v,e,reg in [('HANG1-initial',H1,E1,R1),('HANG3-wrapped',H3,E3,R3)]:
    d=m.derive(v['H'],v['gpuring'],v['mmu-readback'],m.parse_regs(reg),e)
    out['captures'][name]={'source_sha256':{n:m.sha(b) for n,b in v.items()},'derived':d}
Path(__file__).with_name('fixture-evidence.json').write_text(json.dumps(out,indent=2)+'\n',encoding='utf-8')
