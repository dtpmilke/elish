from pathlib import Path
import time
D=Path(__file__).resolve().parent
log=Path('C:/kd/out.log');queue=Path('C:/kd/in.txt');brk=Path('C:/kd/break')
assert not queue.exists() and not brk.exists()
assert (D/'initial-continued.txt').exists()
assert not (D/'diagnostic-break.txt').exists(),'No automatic repeats'
text=log.read_text(errors='replace');start=len(text)
(D/'diagnostic-break.txt').write_text(str(start))
with brk.open('x') as f:f.write('read-only driver diagnosis; keep kd alive\n')
end=time.monotonic()+35
while time.monotonic()<end:
 text=log.read_text(errors='replace');tail=text[start:]
 if 'DbgBreakPoint' in tail or 'Break instruction exception' in tail:break
 time.sleep(1)
else:raise AssertionError('Break-in not confirmed, STOP without commands')
cmd='vertarget; lm m nvt*; lm m qcw*; lm m qcgpio*; lm m qctr*; lm m qcpep*; !devnode 0 1; !reg help; .echo DRIVER_RO_CAPTURE_DONE'
with queue.open('x',encoding='ascii') as f:f.write(cmd+'\n')
end=time.monotonic()+100
while time.monotonic()<end:
 text=log.read_text(errors='replace')
 if any(line.strip()=='DRIVER_RO_CAPTURE_DONE' for line in text[start:].splitlines()):break
 time.sleep(1)
else:
 (D/'driver-diagnosis-partial.log').write_text(text[start:],encoding='utf8')
 raise AssertionError('Capture pending; no g while command running')
(D/'driver-diagnosis.log').write_text(text[start:],encoding='utf8')
assert not queue.exists()
with queue.open('x',encoding='ascii') as f:f.write('g\n')
end=time.monotonic()+10
while queue.exists() and time.monotonic()<end:time.sleep(0.5)
assert not queue.exists(),'g pending'
print(text[start:])
print('READONLY_CAPTURE_COMPLETE; g consumed; Windows resumed')
