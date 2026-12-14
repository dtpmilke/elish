"""r9 debugger coordinator. Each action uses the stored owner and fresh KD receipts."""
from pathlib import Path
import json
import os
import re
import subprocess
import sys
import time
import uuid
import psutil

from prepare_signed import R, SIGNED, SIGNED_SHA, T, verify
from host_publication import HostPlan
from host_head import HeadPlan

sys.path[:0] = [str(T/'hfi1-capture'), str(T/'hfi1r6')]
import capture
from logger import LoggerPlan, rows

LIVE = R/'live'
KD = Path('C:/kd')
PS = 'C:/Windows/System32/WindowsPowerShell/v1.0/powershell.exe'
os.environ['PSModulePath'] = 'C:/Windows/System32/WindowsPowerShell/v1.0/Modules'


def load(path):
    return json.loads(path.read_text(encoding='utf-8-sig'))


def store(name, value):
    with (LIVE/name).open('x', encoding='utf-8') as f:
        json.dump(value, f, indent=2)


def state():
    for _ in range(25):
        try:
            return load(KD/'status.json')
        except (PermissionError, FileNotFoundError, json.JSONDecodeError):
            time.sleep(.08)
    return load(KD/'status.json')


def kd(label, command, *, blob=False):
    if command.startswith('.printf'):
        command += '; .echo'
    name = f'{label}-{uuid.uuid4().hex[:8]}'
    args = [PS, '-NoProfile','-ExecutionPolicy','Bypass','-File','C:/elish-pc/tools/kd-v3/kd-send.ps1']
    if command == 'g':
        args.append('-Continue')
    else:
        path = LIVE/(name+'.kd')
        path.write_text(command+'\n', encoding='ascii')
        args.extend(['-CommandFile',str(path),'-NoNormalize'])
        if blob:
            args.append('-AllowDanger')
    p = subprocess.run(args, capture_output=True, timeout=50)
    record = json.loads(p.stdout.decode('utf-8-sig'))
    if isinstance(record, list):
        record, = record
    store(name+'.json',record)
    assert p.returncode == (3 if command=='g' else 0) and record['Consumed'], record
    if command != 'g':
        assert record['Ack']==f"__KD_ACK_{record['RequestId']}_END__" and record['TargetState']=='break', record
    return record


def identify():
    verify()
    s = state()
    assert s['State']=='break'
    reply = kd('entry', 'r pc')
    pc = int(re.search(r'\bpc=([0-9a-fA-F`]+)',reply['Output'])[1].replace('`',''),16)
    base = pc-0x1335f0
    modules = kd('module','lmvm qcdxkm8250')['Output'].lower().replace('`','')
    assert f'{base:016x}' in modules and 'qcdxkm8250' in modules
    import pefile
    pe = pefile.PE(str(SIGNED),fast_load=True)
    check = kd('checksum', f'.printf "R9IMAGE %x", dwo(0x{base+pe.OPTIONAL_HEADER.get_field_absolute_offset("CheckSum"):x})')['Output']
    assert re.search(rf'R9IMAGE 0*{pe.OPTIONAL_HEADER.CheckSum:x}\b',check,re.I), check
    pin=dict(base=base, owner=uuid.uuid4().hex, boot_id=s['BootId'], kd_pid=s['KdPid'],
             wrapper=s['WrapperPid'],session=f"{s['WrapperPid']}:{s['KdPid']}:{s['WrapperStartTicks']}",
             image=SIGNED_SHA)
    store('identity.json',pin)
    return pin


def known():
    pin = load(LIVE/'identity.json')
    s=state()
    assert (s['BootId'],s['KdPid'],s['WrapperPid'])==(pin['boot_id'],pin['kd_pid'],pin['wrapper'])
    return pin


def arm():
    p=identify()
    logger=LoggerPlan(p['base'],p['owner'])
    pub=HostPlan(p['base'],p['owner'],SIGNED)
    inv=kd('inventory','bl')['Output']
    kd('install18',logger.install(inv))
    kd('install20',pub.install(kd('inventory','bl')['Output']))
    inv=kd('armed','bl')['Output']
    assert logger.check(inv) and pub.clear(inv)=='bc 20'
    kd('observe','g')


def at_logger():
    p=known()
    base=p['base']
    ctx=kd('logger-context', '.printf "R9CTX %p %p %p %x", @pc, @lr, @$thread, @w0')['Output']
    m=re.search(r'R9CTX (\w+) (\w+) (\w+) (\w+)',ctx)
    pc,lr,thread,ident=(int(x,16) for x in m.groups())
    assert (pc,lr,ident)==(base+0x10920,base+0x2bec5c,0x497)
    inv=kd('logger-inventory','bl')['Output']
    assert 19 not in rows(inv)
    cmd=LoggerPlan(base,p['owner']).clear(inv)
    assert cmd
    kd('clear18',cmd)
    cmd=HostPlan(base,p['owner'],SIGNED).clear(inv)
    assert cmd
    kd('clear20',cmd)
    mark=f"[R9-RETURN:{p['owner']}]"
    kd('arm19',f'bp19 /1 /t 0x{thread:x} 0x{lr:x} ".echo {mark}; r pc"')
    assert mark in kd('inventory19','bl')['Output']
    store('timeout-thread.json',dict(thread=thread,pc=pc,lr=lr))
    kd('to-return','g')


class Wire:
    def __init__(self, a, plan):
        self.a=a
        self.plan=plan
        self.last=a['cursor']
        self.head=None
        self.before=None

    def inspect(self):
        known()
        s=state()
        assert s['State']=='break' and s['BreakSinceUtc']==self.a['break_since']
        pos=int(self.last.split(':')[1])
        assert (KD/'out.log').stat().st_size==pos, 'outside output since acknowledged command'
        return dict(self.a,stop_id=self.a['break_since'],history_cursor=self.last,hit_cursor=self.a['cursor'],
                    history_proven=True,raw_since_hit='',stopped=True,pending=False)

    def request(self, label, cmd, blob=False):
        self.inspect()
        rep=kd(label,cmd,blob=blob)
        assert rep['BootId']==self.a['boot_id'] and rep['LogPos']==self.last
        self.last=rep['LogPosEnd']
        self.inspect()
        return rep

    def send(self, cmd, ordinal, expected_blob_bytes, path):
        step=self.plan[ordinal-1]
        assert step['command']==cmd and step['expected_blob_bytes']==expected_blob_bytes
        if ordinal==8:
            self.head=HeadPlan(self.a,(LIVE/'capture/hfi1r9-H.bin').read_bytes())
            head_reply=self.request('head-before',self.head.command('before'))
            try:
                self.before=self.head.parse(head_reply['Output'],'before')
            except ValueError as reason:
                store('head-before-unresolved.json',dict(reason=str(reason)))
        rep=self.request('capture-'+str(ordinal),cmd,bool(expected_blob_bytes))
        start,end=[int(rep[k].split(':')[1]) for k in ('LogPos','LogPosEnd')]
        raw=(KD/'out.log').read_bytes()[start:end].decode(errors='replace')
        if ordinal==8:
            head_reply=self.request('head-after',self.head.command('after'))
            if self.before:
                try:
                    after=self.head.parse(head_reply['Output'],'after')
                    store('head-bracket.json',self.head.compare(self.before,after))
                except ValueError as reason:
                    store('head-after-unresolved.json',dict(reason=str(reason)))
        return dict(raw=raw,sender=rep,request_id=rep['RequestId'],ack=rep['Ack'],success=True)


def collect():
    p=known()
    thread=load(LIVE/'timeout-thread.json')['thread']
    ret=p['base']+0x2bec5c
    reply=kd('return-context','.printf "R9RET %p %p %p %x", @pc, @lr, @$thread, @w23')
    match=re.search(r'R9RET (\w+) (\w+) (\w+) (\w+)',reply['Output'])
    assert tuple(int(i,16) for i in match.groups())==(ret,ret,thread,0x102)
    a=dict(boot_id=p['boot_id'],session=p['session'],module_base=p['base'],module_incarnation=p['image'],
           owner=p['owner'],break_since=state()['BreakSinceUtc'],cursor=reply['LogPosEnd'],
           origin='THREAD_BREAK_AT_RETURN',thread=thread)
    verify()
    capture.generator.SHA256=SIGNED_SHA
    plan=capture.generator.generate(p['base'],p['boot_id'],'hfi1r9',SIGNED)['commands']
    wire=Wire(a,plan)
    workdir=Path(psutil.Process(p['kd_pid']).cwd())
    result=capture.capture(wire,a,workdir,LIVE/'capture','hfi1r9',SIGNED)
    print(json.dumps(result),flush=True)
    assert result['status']=='COMPLETE'


def wait_stop(marker, timeout):
    end=time.monotonic()+timeout
    while time.monotonic()<end:
        s=state()
        if s['State']=='break':
            tail=(KD/'out.log').read_bytes()[-12000:].decode(errors='replace')
            # Accept only an actual marker line, never echoed breakpoint commands.
            if re.search(r'(?m)^\s*(?:(?:\d+: )?kd>\s*)*'+re.escape(marker)+r'\s*$',tail):
                return
            if s.get('BreakSeconds',0)>3:
                raise RuntimeError('unexpected KD break: '+tail[-1200:])
        if s['State']=='no_debuggee':
            raise RuntimeError('debuggee disconnected')
        time.sleep(.4)
    raise TimeoutError(marker)


def sequence():
    wait_stop('[HFI-ENTRY-STOP]',300)
    arm()
    observed()


def observed():
    p=known()
    wait_stop(f"[HFI-LOGGER-STOP:{p['owner']}]",360)
    at_logger()
    wait_stop(f"[R9-RETURN:{p['owner']}]",90)
    collect()


if __name__=='__main__':
    {'arm':arm,'logger':at_logger,'capture':collect,'sequence':sequence,'observe':observed}[sys.argv[1]]()
