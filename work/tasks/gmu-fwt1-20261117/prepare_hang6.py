"""Versioned HANG6 wiring and source-proven RAM-only RPTR supplement; no I/O."""
from pathlib import Path
h=Path(__file__).resolve().parent
def write(name,s):
    (h/name).write_text(s,encoding='utf-8-sig',newline='\r\n')
s=(h/'capture-hang1.ps1').read_text(encoding='utf-8-sig')
old=" '.echo [HANG-CAPTURE-END]'"
assert s.count(old)==1
extra=""" ('.if (dwo(@$t18+0x1b60) == 0) { .if (poi(@$t18+0x19e8) == (poi(@$t18+0x298)+0x18)) { .if ($vvalid(poi(@$t18+0x298),0x1c)) { .writemem '+$base+'memstore-rptr.bin poi(@$t18+0x298) L?0x1c } .else { .echo [RPTR-MEMSTORE-NOT-MAPPED] } } .else { .echo [RPTR-IDENTITY-REJECT] } } .else { .echo [RPTR-BRANCH-UNSUPPORTED] }'),
 ('.if ($vvalid(poi(@$t18+0x12c8),0x10)) { .if (dwo(poi(@$t18+0x12c8)) == 0x4000) { .writemem '+$base+'ring-state.bin poi(@$t18+0x12c8) L?0x10 } .else { .echo [RING-HEADER-CAPACITY-REJECT] } } .else { .echo [RING-HEADER-NOT-MAPPED] }'),
 '.echo [HANG-CAPTURE-END]'"""
s=s.replace(old,extra)
old="@{'gpuring'=0x10000;'mmu-readback'=0x18}"
assert s.count(old)==1
s=s.replace(old,"@{'gpuring'=0x10000;'mmu-readback'=0x18;'memstore-rptr'=0x1c;'ring-state'=0x10}")
write('capture-hang6-base.ps1',s)
jobs=[('capture-hang5-hang.ps1','capture-hang6-hang.ps1',[("'capture-hang1.ps1'","'capture-hang6-base.ps1'"),("'buffer-review/HANG5/capture_ib_ram.py'","'buffer-review/HANG6/capture_ib_ram.py'")]),
      ('capture-hang5.ps1','capture-hang6.ps1',[("'capture-hang5-hang.ps1'","'capture-hang6-hang.ps1'"),("'buffer-review/HANG5/capture_ib_ram.py'","'buffer-review/HANG6/capture_ib_ram.py'")]),
      ('observe-hang5.ps1','observe-hang6.ps1',[("'capture-hang5.ps1'","'capture-hang6.ps1'")]),
      ('run-hang5.ps1','run-hang6.ps1',[("'observe-hang5.ps1'","'observe-hang6.ps1'")])]
for src,dst,changes in jobs:
    s=(h/src).read_text(encoding='utf-8-sig')
    for old,new in changes:
        assert s.count(old)==1,(src,old)
        s=s.replace(old,new)
    write(dst,s)
print('HANG6_WIRING_PREPARED; independent broker/source/wiring review required')
