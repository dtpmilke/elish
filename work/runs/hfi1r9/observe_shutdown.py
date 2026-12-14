"""Continue only Windows' own resource-wait diagnostics during normal shutdown."""
import re
import time
from live_kd import KD, LIVE, known, state, kd

end=time.monotonic()+600
while time.monotonic()<end:
    s=state()
    if s['State']=='no_debuggee' or (LIVE/'restore-boot.log').exists():
        break
    known()
    if s['State']=='break':
        raw=(KD/'out.log').read_bytes()[-1400:].decode(errors='replace')
        if re.search(r'Possible deadlock\. Use !locks [0-9a-f]+.*?Break instruction exception - code 80000003.*?nt!ExpWaitFor(?:Fast)?Resource\+0x[0-9a-f]+:\s*[0-9a-f`]+ d43e0000 brk\s+#0xF000\s*$',raw,re.I|re.S):
            before=s['BreakSinceUtc']
            proof=kd('shutdown-resource-pc','ln @pc')
            if re.search(r'nt!ExpWaitFor(?:Fast)?Resource\+0x[0-9a-f]+',proof['Output'],re.I) and state()['BreakSinceUtc']==before:
                kd('shutdown-continue','g')
                print('continued resource wait',before,flush=True)
            else:
                raise RuntimeError(proof['Output'])
        elif s.get('BreakSeconds',0)>3:
            print('other stop',raw[-360:],flush=True)
            break
    time.sleep(1)
