"""Follow the two preset-owned KD stops. Requires an explicit future live run."""
import argparse
import hashlib
import json
from pathlib import Path
import re
import struct
import sys
import time

from capture import RING, RING_SIZE, decode
from trigger import CALL_RVA, HERE, boundary, kd_path

sys.path.insert(0,str(HERE.parent/'hfi1r14'))
from host import state, boot
from worker import KD, check_receipt


def first_files(folder):
    cut = boundary((folder/'event540.bin').read_bytes())
    ring = decode((folder/'ring.bin').read_bytes())
    adapter, = struct.unpack('<Q',(folder/'ring-port.bin').read_bytes())
    callback, = struct.unpack('<Q',(folder/'ring-callback.bin').read_bytes())
    struct.unpack('<III',(folder/'ring-fences.bin').read_bytes())
    if adapter!=cut['adapter'] or not callback or not ring['adapter'] or not ring['engine']:
        raise ValueError('Incomplete or inconsistent QCDX binding at the TDR')
    return cut,ring,callback


def later_ring(folder,kd_dir,identity,fatal):
    debugger=KD(kd_dir,folder,fatal)
    if debugger.pin!=identity:
        raise RuntimeError('Post window belongs to a different boot')
    if not fatal:
        if debugger.state()['State']!='running':
            return False
        code,reply=debugger.call('kd-break',[],'window-break',5)
        if code or reply.get('Code')!='ok':
            return False
        # The post marker may have won the race with our break request.
        if (folder/'ring-post.bin').is_file():
            return False
        event=debugger.read('.lastevent','window-event')
        if re.search(r'Breakpoint\s+\d+\s+hit',event,re.I):
            raise RuntimeError('Another breakpoint won the fallback race')
    try:
        path=folder/'ring-window.bin'
        debugger.read(f'.writemem "{kd_path(path)}" qcdxkm8250+0x{RING:x} L?0x{RING_SIZE:x}','window-copy',15)
        later=decode(path.read_bytes())
        _,first,_=first_files(folder)
        if any(later[k]!=first[k] for k in ('adapter','engine','os_handle')):
            raise RuntimeError('Late ring changed binding')
        return True
    finally:
        if not fatal and debugger.state()['State']=='break':
            listing=debugger.read('bl','window-breakpoints')
            if re.search(r'(?m)^\s*24\s+e\s+.*on-post\.kd',listing,re.I):
                debugger.read('bc 24','remove-window-marker')
            code,reply=debugger.call('kd-send',['-Continue'],'window-resume',8,cleanup=True)
            check_receipt(reply,code,identity[0],resume=True)


def watch(folder, kd_dir, seconds, post_seconds):
    prep = json.loads((kd_dir/'prep-report.json').read_bytes().decode('utf-8-sig'))
    identity = boot(state(kd_dir))
    if (prep['Outcome']!='go_sent' or prep['BootId']!=identity[0] or
            prep['PresetSha1'].lower()!=hashlib.sha1((folder/'preset.kd').read_bytes()).hexdigest()):
        raise RuntimeError('Current KD boot does not match this preset')
    if not re.search(r'(?mi)(?:^|kd>\s*)\s*23\s+e[^\n]*on-event\.kd',prep['Breakpoints']):
        raise RuntimeError('Initial breakpoint 23 was not confirmed by KD')
    manifest = json.loads((HERE/'candidate/manifest.json').read_bytes())
    post_pc = manifest['post_preempt_rva']
    end = time.monotonic()+seconds
    for phase,filename in [('tdr','event540.bin'),('post','ring-post.bin')]:
        next_window = time.monotonic()+post_seconds
        while time.monotonic()<end:
            s = state(kd_dir)
            if boot(s)!=identity:
                raise RuntimeError(f'{phase}: boot changed')
            if s['State']=='target_fatal':
                if phase=='post' and s.get('FatalCollected'):
                    later_ring(folder,kd_dir,identity,True)
                    return
                if phase=='tdr': raise RuntimeError('Fatal before TDR acquisition')
            if s['State']=='break' and (folder/filename).is_file():
                break
            if phase=='post' and s['State']=='running' and time.monotonic()>=next_window:
                if later_ring(folder,kd_dir,identity,False):
                    return
                next_window=end
            time.sleep(.15)
        else:
            raise TimeoutError(f'{phase}: corresponding stop not observed')
        debugger = KD(kd_dir,folder,False)
        if debugger.pin!=identity:
            raise RuntimeError('Boot changed during acquisition')
        cut, ring, callback = first_files(folder)
        if phase=='tdr':
            condition = (f'(@pc==dxgmms2+0x{CALL_RVA:x}) & (poi(@sp+8)==0x{cut["adapter"]:x}) & '
                         f'(@$t10==0x{ring["adapter"]:x}) & (@$t16==0x{callback:x})')
        else:
            tail = decode((folder/filename).read_bytes())
            if any(ring[k]!=tail[k] for k in ('adapter','engine','os_handle')):
                raise RuntimeError('Post-IRQ snapshot changed adapter')
            condition = (f'(@pc==qcdxkm8250+0x{post_pc:x}) & (@x20==0x{ring["adapter"]:x}) & '
                         f'(@x19==0x{callback:x}) & (dwo(@sp+0x30)==2)')
        text = debugger.read('.if ('+condition+') { .echo R16_OWN_STOP } .else { .echo R16_FOREIGN_STOP }',phase+'-identify')
        if not re.search(r'(?:^|kd>\s*)R16_OWN_STOP\s*$',text,re.M):
            raise RuntimeError('Stop ownership not verified')
        if phase=='tdr':
            arm = (folder/'arm-post.kd').read_text().strip()
            listing = debugger.read('bl','before-post',30)
            if not re.search(r'(?:^|kd>\s*)\s*24\s+[ed]\s+',listing,re.M):
                debugger.read(arm,'arm-post')
                listing = debugger.read('bl','verify-post',30)
            expected = arm.split('"',1)[1].rstrip('"')
            symbol = f'qcdxkm8250+0x{post_pc:x}'
            pattern = (r'(?:^|kd>\s*)\s*24\s+e\s+[^\n]*(?:\r?\n)?'
                       + re.escape(symbol) + r'\s+"' + re.escape(expected) + '"')
            if not re.search(pattern,listing,re.M|re.I):
                raise RuntimeError('Post marker registration not confirmed')
        debugger.state()
        code, reply = debugger.call('kd-send',['-Continue'],phase+'-resume',8,cleanup=True)
        check_receipt(reply,code,identity[0],resume=True)


if __name__=='__main__':
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument('--live',action='store_true',required=True)
    cli.add_argument('--out',type=Path,required=True)
    cli.add_argument('--kd-dir',type=Path,default=Path('C:/kd'))
    cli.add_argument('--seconds',type=int,default=600)
    cli.add_argument('--post-seconds',type=float,default=8)
    args=cli.parse_args()
    watch(args.out.resolve(),args.kd_dir,args.seconds,args.post_seconds)
