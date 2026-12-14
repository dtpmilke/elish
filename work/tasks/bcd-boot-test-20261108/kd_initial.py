from pathlib import Path
import sys,time
D=Path(__file__).resolve().parent
log=Path('C:/kd/out.log');queue=Path('C:/kd/in.txt')
mode=sys.argv[1:]
text=log.read_text(errors='replace')
assert 'DebugService2+0x8' in text and 'System Uptime: 0 days 0:00:04.860' in text
assert not queue.exists(),'Queue busy'
if mode==['capture-initial']:
 cmd='vertarget; .lastevent; .echo INITIAL_BCD_BOOT_CAPTURE_DONE'
elif mode==['continue-initial']:
 assert any(line.strip()=='INITIAL_BCD_BOOT_CAPTURE_DONE' for line in text.splitlines())
 assert not (D/'initial-continued.txt').exists(),'No duplicate g'
 cmd='g'
else:raise AssertionError('EXPLICIT MODE REQUIRED')
with queue.open('x',encoding='ascii') as f:f.write(cmd+'\n')
if mode==['continue-initial']:(D/'initial-continued.txt').write_text('g queued after confirmed fresh initial break\n')
end=time.monotonic()+30
while time.monotonic()<end:
 text=log.read_text(errors='replace')
 if mode==['capture-initial'] and any(line.strip()=='INITIAL_BCD_BOOT_CAPTURE_DONE' for line in text.splitlines()):break
 if mode==['continue-initial'] and not queue.exists() and '>>> g' in text:break
 time.sleep(1)
else:raise AssertionError('Command not confirmed; STOP')
(D/(mode[0]+'.log')).write_text(text,encoding='utf8')
print(text[-11000:])
