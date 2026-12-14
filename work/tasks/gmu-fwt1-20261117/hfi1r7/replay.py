"""Compare archived r5/r6 stopped runtime, host timing and binary L0. No device I/O."""
import argparse
from datetime import datetime
import hashlib
import json
from pathlib import Path
import re
import struct

DEFAULT_RUNS = Path(__file__).resolve().parents[3] / 'runs'
SHA = {
    'hfi1r5': '85aacba37ad1a0e8d418b01dc10dad6216997c4637857810842b0a8362c22126',
    'hfi1r6': '14714dfc4e27352d484a9cf822ab80d12955fd064e91756bc383421e3a762c5a',
}
FREQUENCY_ASSUMPTION = 19_200_000


def require(condition, message):
    if not condition:
        raise ValueError(message)


def read(path):
    return json.loads(path.read_text(encoding='utf-8-sig'))


def utc(value):
    result = datetime.fromisoformat(value[:-1] + '+00:00' if value.endswith('Z') else value)
    require(result.utcoffset() is not None, 'naive host clock sample')
    return result.timestamp()


def clean_lines(raw):
    return [re.sub(r'^(?:(?:\d+: )?kd>\s*)+', '', line).strip()
            for line in raw.decode().splitlines()]


def decode(run, module_base):
    data = (run/(run.name+'-l0.bin')).read_bytes()
    sha = hashlib.sha256(data).hexdigest()
    require(len(data) == 0x2800 and sha == SHA[run.name], 'wrong L0 size/digest')
    rows = []
    for slot, (timestamp, sequence, lr, *args, event) in enumerate(struct.iter_unpack('<Q8I', data)):
        if timestamp or sequence or lr:
            rows.append(dict(slot=slot, sequence=sequence, timestamp=timestamp, id=event,
                             rva=(lr-module_base) & 0xffffffff, args=args))
    archived = read(run/'l0-analysis.json')
    require(archived['records'] == rows and archived['sha256'] == sha, 'archive disagrees with binary L0')
    require(all(a['timestamp'] < b['timestamp'] and a['sequence'] < b['sequence']
                for a, b in zip(rows, rows[1:])), 'records out of order')
    return rows


def check_run(run):
    r6 = run.name == 'hfi1r6'
    diag = run/'diagnostic' if r6 else run
    control = diag/'control'
    owner = read(diag/'ownership.json')
    runtime = read(run/'runtime.json')
    raw = (run/'kd-before-return.log').read_bytes()
    base = runtime['module_base']
    require(owner['identity']['module_base'] == base and owner['state'] == 'cleared', 'wrong owned module')
    entry = read(run/'entry-go.json')
    generation, begin, creation = entry['LogPos'].split(':')

    def pos(cursor):
        gen, index, created = cursor.split(':')
        require((gen, created) == (generation, creation) and int(begin) <= int(index) <= len(raw),
                'cursor outside this run')
        return int(index)

    def ack(sender):
        require(sender['BootId'] == runtime['boot_id'] and sender['State'] == 'acknowledged'
                and sender['Consumed'] and sender['ExitCode'] == 0 and not sender['Errors']
                and sender['Ack'] == f"__KD_ACK_{sender['RequestId']}_END__", 'sender receipt invalid')
        start, end = map(pos, (sender['LogPos'], sender['LogPosEnd']))
        require(start <= end, 'raw interval reversed')
        lines = clean_lines(raw[start:end])
        require(lines.count(sender['Ack']) == 1, 'standalone ACK missing')
        return lines

    offsets = []
    bridge = {}
    owner_bp = owner['breakpoint']
    require(owner_bp['id'] == 17 and owner_bp['address'] == base+0x2bec5c
            and owner_bp['owner'] == owner['owner'], 'wrong ID17')
    for f in control.glob('*-confirmed.json'):
        record = read(f)
        if 'bridge' not in record:
            continue
        b = record['bridge']
        s = record['sender']
        pending = read(f.with_name(f.name.replace('confirmed','pending')))
        payload = [json.loads(line[len('HFI_BRIDGE_JSON:'):]) for line in ack(s)
                   if line.startswith('HFI_BRIDGE_JSON:')]
        require(payload == [b] and b['ok'] and b['hr'] == 0 and not b['facts']['hit_confirmed']
                and b['facts']['module_base'] == base and b['facts']['module_incarnation'] ==
                owner['identity']['module_incarnation'], 'native response mismatch')
        # For monotonic m and UTC u, assume UTC=m+offset across this short run.
        # The sender timestamps completion between exchange start and finish.
        stamp = utc(s['CompletedUtc'])
        offsets.append((stamp-record['finished'], stamp-pending['started']))
        if b['operation'] in ('install','clear'):
            require(b['operation'] not in bridge and b['owner']==owner['owner'], 'wrong mutation')
            bridge[b['operation']] = record
    install, clear = bridge['install'], bridge['clear']
    require(install['bridge']['before']['pc'] == base+0x1335f0 and
            install['bridge']['after']['breakpoints']==[owner_bp] and
            clear['bridge']['before']['breakpoints']==[owner_bp] and not clear['bridge']['after']['breakpoints']
            and clear['post_context']['identity']==owner['identity'], 'entry/clear snapshot mismatch')

    if r6:
        files = list(control.glob('wire-*-dispatched.json'))
        require(len(files)==1, 'expected one r6 g')
        go = read(files[0].with_name(files[0].name.replace('dispatched','sender')))
        plan = read(control/'logger-intent.json')
        require(plan['owner']==owner['owner'] and plan['address']==base+0x10920 and
                f'@lr == 0x{base+0x2bec5c:x}' in plan['command'] and '@w0 == 0x497' in plan['command'],
                'wrong r6 logger filter')
        ordinary = []
        for f in control.glob('wire-*-confirmed.json'):
            request = read(f.with_name(f.name.replace('confirmed','pending')))
            sender = read(f.with_name(f.name.replace('confirmed','sender')))
            require('>>> '+request['command'] in ack(sender), 'missing wire command')
            ordinary.append((pos(sender['LogPos']),request['command']))
        require([cmd for _, cmd in sorted(ordinary)] ==
                ['bl',plan['command'],'bl','bl','bc 18','bl'], 'unexpected ID18 history')
        stopped, = [read(p) for p in control.glob('wire-*-stop.json')]
        observed = read(control/'observed-stop.json')
        require(observed['interrupted'] and observed['stop']['reason']=='foreign'
                and observed['stop']['marker']=='', 'missing control break')
        end = pos(stopped['cursor'])
    else:
        go = read(run/'hfi-go.json')
        end = pos(clear['sender']['LogPos'])
    require(go['State']=='dispatched_not_completed' and go['Consumed'] and go['ExitCode']==3
            and go['BootId']==runtime['boot_id'], 'unconfirmed go')
    require(pos(install['sender']['LogPosEnd']) <= pos(go['LogPos']) < end <= pos(clear['sender']['LogPos']),
            'go/stop/clear order violated')
    active = raw[pos(go['LogPos']):end]
    if r6:
        require(stopped['raw'].encode()==active and observed['raw'].encode()==active, 'r6 event interval changed')
    lines = clean_lines(active)
    require(lines.count('>>> g')==1 and lines.count('>>> [break-in requested]')==1 and
            lines.count('Break instruction exception - code 80000003 (first chance)')==1 and
            not any(re.fullmatch(r'\[HFI-(?:LOGGER|TIMEOUT)-STOP:[0-9a-f]{32}\]', line) for line in lines),
            'unexpected stop marker or debugger run history')
    outcome = read(run/'control-result.json')
    require(outcome['deadline_met'] and ((outcome.get('cleanup17'),outcome.get('cleanup18'))==('CLEARED','CLEARED')
            if r6 else outcome['cleanup_status']=='CLEARED'), 'cleanup incomplete')
    l0_sender, = read(run/'l0-receipt.json')
    require('Writing 2800 bytes.....' in ack(l0_sender)
            and pos(clear['sender']['LogPosEnd']) <= pos(l0_sender['LogPos']), 'L0 dump not confirmed')

    go_utc = utc(go['CompletedUtc'])
    entry_since = read(run/'runtime-probe.json')['Status']['Raw']['BreakSinceUtc']
    entry_utc = utc(entry_since)
    brk = read(next(control.glob('*-break-pending.json')))['start']
    low, high = max(x for x,_ in offsets), min(y for _,y in offsets)
    require(low <= high, 'no consistent UTC/monotonic mapping')
    rows = decode(run, base)
    matches = [r for r in rows if r['id']==0x497 and r['rva']==0x2bec5c]
    result = dict(
        host_utc=dict(entry_break_since=entry_since, go_receipt=go['CompletedUtc'],
                      install_receipt=install['sender']['CompletedUtc'], clear_receipt=clear['sender']['CompletedUtc']),
        entry_stop_to_go_receipt_s=round(go_utc-entry_utc, 6),
        install_receipt_to_go_receipt_s=round(go_utc-utc(install['sender']['CompletedUtc']), 6),
        ownership_start_to_break_request_s=round(brk-owner['start'], 6),
        go_receipt_to_break_request_s_bounded=[round(brk+bound-go_utc,6) for bound in (low,high)],
        l0_records=len(rows), l0_sha256=SHA[run.name], timeout_records=matches)
    if r6:
        result['host_utc']['control_break_since']=stopped['break_since']
        result['go_receipt_to_control_break_since_s']=round(utc(stopped['break_since'])-go_utc,6)
    return result, rows


def replay(runs=DEFAULT_RUNS):
    r5, a = check_run(runs/'hfi1r5')
    r6, b = check_run(runs/'hfi1r6')
    common = lambda r: (r['slot'],r['sequence'],r['id'],r['rva'])
    require(len(a)==32 and len(b)==10 and [common(r) for r in a[:10]]==[common(r) for r in b],
            'different event prefix')
    m, = r5['timeout_records']
    require(m['slot']==28 and m['sequence']==608 and not r6['timeout_records'], 'unexpected timeout signature')
    deltas = []
    for i in range(1,len(b)):
        x, y = [records[i]['timestamp']-records[i-1]['timestamp'] for records in (a,b)]
        deltas.append(dict(sequence=f"{a[i-1]['sequence']}->{a[i]['sequence']}",r5_ticks=x,r6_ticks=y,
                           extra_ms_if_19_2MHz=round((y-x)*1000/FREQUENCY_ASSUMPTION,3)))
    remaining = m['timestamp']-a[9]['timestamp']
    extra = (b[9]['timestamp']-b[0]['timestamp']) - (a[9]['timestamp']-a[0]['timestamp'])
    return dict(r5=r5, r6=r6, paired_intervals=deltas,
        prefix_extra_ticks_r6=extra, prefix_extra_s_if_19_2MHz=round(extra/FREQUENCY_ASSUMPTION,6),
        r5_seq31_to_timeout=dict(
        ticks=remaining, seconds_if_19_2MHz=round(remaining/FREQUENCY_ASSUMPTION,6)),
        timing_basis=dict(host='CompletedUtc is sender completion, not the exact moment of CPU resume.',
                          break_request_bounds='Intersection of per-exchange UTC offset bounds, assuming a stable host wall clock.',
                          target='Raw ticks are observed. The 19.2 MHz conversion assumes this counter frequency; the active timer source is not recorded.'))


if __name__ == '__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--runs',type=Path,default=DEFAULT_RUNS)
    print(json.dumps(replay(parser.parse_args().runs),indent=2))
