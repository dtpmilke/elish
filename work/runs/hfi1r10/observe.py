"""Observe a future boot already stopped at QCDX DriverEntry. No target I/O on import."""
import argparse
import json
import os
from pathlib import Path
import re
import subprocess
import time
import uuid

from plan import DIGEST, GATE, RETRY_BYTES, RETRY_RVA, ROOT, Point, image, make_points, module_base, rows

def load(path):
    return json.loads(path.read_text(encoding='utf-8-sig'))

def check_receipt(record, code, boot, resume=False):
    if (code != (3 if resume else 0) or record['BootId'] != boot or
            not record['Consumed'] or record['Errors'] or
            record['TargetState'] not in (('running','break') if resume else ('break',))):
        raise RuntimeError(record)
    if resume and record['State'] != 'dispatched_not_completed':
        raise RuntimeError(record)
    if not resume and record['Ack'] != f"__KD_ACK_{record['RequestId']}_END__":
        raise RuntimeError(record)
    return record

def numbers(output, token, count):
    match = re.search(r'(?m)(?:^|kd>\s*)'+token+r'((?: [a-fA-F0-9`]+){'+str(count)+r'})\s*$', output)
    if not match:
        raise ValueError(output)
    return tuple(int(word.replace('`',''),16) for word in match[1].split())

class Session:
    def __init__(self, out, kd_dir):
        self.out, self.dir = out, kd_dir
        self.pin = None
        self.seq = 0
        state = self.state()
        if state['State'] != 'break' or state['FatalPhase'] or state['HeldRequest']:
            raise ValueError('expected a held, idle DriverEntry stop')
        self.pin = self.identity(state)
        self.boot = state['BootId']

    @staticmethod
    def identity(s):
        return (s['BootId'],s['WrapperPid'],s['WrapperStartTicks'],s['KdPid'])

    def state(self):
        for attempt in range(12):
            try:
                s = load(self.dir/'status.json')
                break
            except (PermissionError, FileNotFoundError, json.JSONDecodeError):
                if attempt == 11:
                    raise
                time.sleep(.05)
        if self.pin and self.identity(s) != self.pin:
            raise RuntimeError('boot or debugger session changed')
        if s['FatalPhase'] or (self.dir/'blocked-request.json').exists():
            raise RuntimeError('debugger is collecting a fault or a request is unresolved')
        return s

    def send(self, command):
        if self.state()['State'] != 'break':
            raise RuntimeError('target must be stopped')
        self.seq += 1
        stem = self.out/f'{self.seq:03}'
        resume = command == 'g'
        cmdfile = stem.with_suffix('.kd')
        cmdfile.write_text(command+'\n',encoding='ascii')
        opts = ['-Continue'] if resume else ['-CommandFile',str(cmdfile),'-NoNormalize']
        proc = self.invoke('kd-send',opts)
        rec = json.loads(proc.stdout.decode('utf-8-sig'))
        if isinstance(rec,list):
            rec, = rec
        stem.with_suffix('.json').write_text(json.dumps(rec,indent=2))
        self.state()
        return check_receipt(rec,proc.returncode,self.boot,resume)

    def invoke(self, script, opts):
        ps = Path(os.environ['SystemRoot'])/'System32/WindowsPowerShell/v1.0/powershell.exe'
        return subprocess.run([str(ps),'-NoProfile','-File',str(ROOT/f'tools/kd-v3/{script}.ps1'),
                               '-KdDir',str(self.dir),*opts],capture_output=True,timeout=110)

    def interrupt(self):
        if self.state()['State']=='running':
            p=self.invoke('kd-break',['-TimeoutSeconds','25'])
            if p.returncode or load_result(p)['ExitCode'] or self.state()['State']!='break':
                raise RuntimeError('break-in unconfirmed')

    def since(self, cursor):
        gen, offset, epoch = cursor.split(':')
        if str(self.state()['LogGen']) != gen:
            raise RuntimeError('KD log generation changed')
        with (self.dir/'out.log').open('rb') as f:
            stat=os.fstat(f.fileno())
            birth=getattr(stat,'st_birthtime_ns',stat.st_ctime_ns)
            if int(epoch) and birth//100+621355968000000000!=int(epoch):
                raise RuntimeError('KD log file replaced')
            if f.seek(0,2)<int(offset):
                raise RuntimeError('KD log truncated')
            f.seek(int(offset))
            return f.read().decode('ascii',errors='replace')

def load_result(p):
    return json.loads(p.stdout.decode('utf-8-sig'))

def target(session, base, owner):
    def read(cmd, n):
        return numbers(session.send('.printf "R10VAL '+ ' '.join(['%p']*n)+'", '+cmd+'; .echo')['Output'],'R10VAL',n)
    pc, flags, port, idx, h0, h1, thread, cpu, sp = read(
        '@pc,@w19,@w23,@w26,poi(@x21+0x18),poi(@x21+0x20),@$thread,@$prcb,@sp',9)
    slot = (h1>>8)&255
    if pc!=base+GATE or not flags&8 or port!=0 or idx!=0 or h0&255 or h1&255!=1 or slot>=11:
        raise ValueError('first shared branch has unexpected port configuration')
    ctx, = read(f'poi(0x{base+0x21e380+8*slot:x})',1)
    if ctx<0xffff800000000000:
        raise ValueError('invalid controller context')
    obj, setter, symbol = read(f'poi(0x{ctx+0xb58:x}),poi(0x{base+0x14a330:x}),nt!KeSetEvent',3)
    if min(obj,setter)<0xffff800000000000 or setter!=symbol:
        raise ValueError('target KEVENT or imported KeSetEvent could not be verified')
    fields=dict(h0=h0,h1=h1,obj=obj,thread=thread,cpu=cpu,sp=sp)
    line='R10-TARGET '+' '.join(f'{k}={v:x}' for k,v in fields.items())+f' owner={owner}'
    return line,setter

def observe(s, owner, gate_seconds=240, trace_seconds=20, check_retries=False):
    pe=image()
    pc=s.send('r pc')['Output']
    mod=s.send('lmvm qcdxkm8250')['Output']
    base=module_base(pc,mod,pe)
    retry_words = [base+RETRY_RVA+i for i in range(0,len(RETRY_BYTES),4)]
    values = numbers(s.send('.printf "R10FIX '+ ' '.join(['%x']*len(retry_words))+'", '+
                     ','.join(f'dwo(0x{va:x})' for va in retry_words)+'; .echo')['Output'],
                     'R10FIX',len(retry_words))
    if b''.join(word.to_bytes(4,'little') for word in values)!=RETRY_BYTES:
        raise ValueError('loaded driver lacks the r10 retry guard')
    gate, points=make_points(base,owner)
    if check_retries:
        for name, rva in [('RETRY_CHECK', RETRY_RVA), ('PORT_EXIT', 0xf43ac)]:
            body=(f'.catch {{ .printf "R10-{name} port=%x mode=%x handle=%p left=%x '
                  f'sp=%p thread=%p owner={owner}", @w23,@w24,poi(@sp+0x90),'
                  'dwo(@sp+0x18),@sp,@$thread; .echo }; gc')
            points.append(Point(len(points)+1,base+rva,body))
    if rows(s.send('bl')['Output']):
        raise ValueError('existing breakpoints present; inspect their owners')
    installed=[]
    running=False
    prefix=''
    capture=None
    try:
        installed.append(gate)
        s.send(gate.install())
        if not gate.matches(s.send('bl')['Output']):
            raise RuntimeError('entry gate not verified')
        cursor=s.send('g')['LogPos']
        running=True
        until=time.monotonic()+gate_seconds
        while time.monotonic()<until and s.state()['State']=='running':
            time.sleep(.15)
        if s.state()['State']!='break' or not re.search(r'(?m)^(?:\d+: kd>\s*)?R10-GATE-'+owner+r'\s*$',s.since(cursor)):
            raise RuntimeError('shared start gate not confirmed')
        running=False
        prefix,setter=target(s,base,owner)
        probes = [p.address for p in points]
        values = numbers(s.send('.printf "R10CODE '+ ' '.join(['%x']*len(probes))+'", '+
                        ','.join(f'dwo(0x{va:x})' for va in probes)+'; .echo')['Output'],'R10CODE',len(probes))
        if any(v!=int.from_bytes(pe.get_data(va-base,4),'little') for va,v in zip(probes,values)):
            raise ValueError('loaded probe instructions differ from the signed image')
        if not gate.matches(s.send('bl')['Output']):
            raise RuntimeError('gate ownership lost')
        s.send('bc 0')
        installed.clear()
        for p in points:
            installed.append(p)
            s.send(p.install())
        listing=s.send('bl')['Output']
        if set(rows(listing))!={p.number for p in points} or not all(p.matches(listing) for p in points):
            raise RuntimeError('incomplete breakpoint coverage')
        meta=dict(owner=owner,session=s.pin,base=base,ke_set_event=setter,image=DIGEST,entry_armed=True,target=prefix)
        (s.out/'session.json').write_text(json.dumps(meta,indent=2))
        capture=s.send('g')['LogPos']
        running=True
        deadline=time.monotonic()+trace_seconds
        labels=dict(x.split('=',1) for x in prefix.split()[1:])
        while time.monotonic()<deadline and s.state()['State']=='running':
            raw=s.since(capture)
            expected={k:int(labels[k],16) for k in ('thread','sp')}
            expected['handle']=int(labels['h1'],16)
            if any(all(re.search(r'\b'+k+'=0*'+f'{v:x}'+r'\b',line,re.I) for k,v in expected.items())
                   for line in raw.splitlines() if 'R10-WAIT_RETURN ' in line and owner in line):
                time.sleep(3 if check_retries else .3)
                break
            time.sleep(.1)
        if s.state()['State']!='running':
            raise RuntimeError('unexpected debugger stop during observation')
    finally:
        if running:
            s.interrupt()
        try:
            if capture is not None:
                (s.out/'trace.log').write_text(prefix+'\n'+s.since(capture),encoding='utf-8')
        finally:
            if s.state()['State']=='break':
                remaining=rows(listing := s.send('bl')['Output'])
                for p in installed:
                    if p.number in remaining and p.matches(listing):
                        s.send(f'bc {p.number}')
                if rows(s.send('bl')['Output']):
                    raise RuntimeError('unconfirmed cleanup; retained debugger stop')
    # A successful capture leaves the target running. Failed captures retain a stop.
    s.send('g')
    from analyze import analyze
    decoded=analyze((s.out/'trace.log').read_text(encoding='utf-8'),entry_armed=True,
                    image_base=base,ke_set_event=setter)
    (s.out/'result.json').write_text(json.dumps(decoded,indent=2),encoding='utf-8')

if __name__=='__main__':
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--observe-from-entry',action='store_true',required=True)
    ap.add_argument('--check-retries',action='store_true')
    ap.add_argument('--out',type=Path,required=True)
    ap.add_argument('--kd-dir',type=Path,default=Path('C:/kd'))
    opts=ap.parse_args()
    opts.out.mkdir(parents=True,exist_ok=False)
    observe(Session(opts.out.resolve(),opts.kd_dir),uuid.uuid4().hex,check_retries=opts.check_retries)
