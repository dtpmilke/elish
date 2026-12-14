"""Trace the boundary frames of one r13 series from the archived probe log and full ETL."""
import argparse
import json
from pathlib import Path
import re
import subprocess
import tempfile

from replay_frames import only, r12, read_xml, scalar, select_etw
from compositor import rows, DXGI, DXGK, WIN, DWM, surface, compositor_packet


def parse_probe(log):
    identity = re.findall(r'(?m)^pid=([\da-f]+) tid=([\da-f]+) qpc_frequency=', log)
    swap = re.findall(r'(?m)^swap=([\da-f]+) hwnd=', log)
    if len(identity) != 1 or len(swap) != 1:
        raise ValueError('Probe identity ambiguous')
    frames = {}
    for line in log.splitlines():
        m = re.match(r'^frame=([\da-f]+) (.*)$', line)
        if not m:
            continue
        number = int(m[1], 16)
        fields = {k:int(v,16) for k,v in re.findall(r'(\w+)=(?:0x)?([\da-f]+)', m[2])}
        if 'expected' in fields:
            if number != len(frames)+1:
                raise ValueError('Discontinuous probe log')
            frames[number] = {'expected': fields['expected']}
        data = frames[number]
        if 'present begin' in line:
            data['present_begin'] = fields['qpc']
        if 'present returned' in line:
            data['present_hr'] = hex(fields['hr'])
        for key in ('fence_value','accepted','statistics_present','refresh','sync_qpc'):
            if key in fields:
                data[key] = fields[key]
    return *(int(v,16) for v in identity[0]), int(swap[0],16), frames


def scopes(records, pid, tid, swap):
    """Only the probe's sole swapchain and serial render thread may supply calls."""
    calls = []
    active = None
    for row in records:
        if (row.pid, row.tid) != (pid, tid):
            continue
        if row.provider == DXGI and row.event == 42:
            if active or row.values.get('pIDXGISwapChain') != swap or row.values.get('Flags') != 0:
                raise ValueError('Unexpected/nested DXGI Present on probe thread')
            active = dict(start=row.ordinal, submit=[], surface=[], stop=None)
            calls.append(active)
        elif row.provider == DXGI and row.event == 43:
            if active is None:
                raise ValueError('Missing probe DXGI start')
            active.update(stop=row.ordinal, result=row.values.get('Result'))
            active = None
        elif active and row.provider == WIN and row.event == 201:
            active['surface'].append(row)
        elif active and row.provider == DXGK and row.event == 178 and row.values.get('bPresent'):
            active['submit'].append(row)
    return calls


def identify(number, frame, call, records, scheduler, capture, xml, display):
    result = dict(frame=number, probe=frame)
    if not call:
        return {**result,'first_gap':'dxgi_present_start'}
    result['present_start'] = call['start']
    packet = only(call['submit'])
    if not packet:
        return {**result,'first_gap':'app_present_packet'}
    result.update(app_submit=packet.ordinal, app_sequence=packet.values['SubmitSequence'])
    fields = ('hContext','SubmitSequence','pQueuePacket','PacketType')
    identity = tuple(packet.values.get(key) for key in fields)
    if None not in identity:
        matching = [(i,e,d) for i,e,d in scheduler if e in (178,180) and
                    tuple(scalar(d,k) for k in fields) == identity]
        # A reused queue-packet pointer or sequence alone cannot identify a completion.
        if len(matching) == 2 and matching[0][:2] == (packet.ordinal,178) and matching[1][1] == 180:
            i,_,d = matching[1]
            result['queue_stop'] = dict(event=i,context=hex(identity[0]),queue_packet=hex(identity[2]),
                                        preempted=scalar(d,'bPreempted'),timed_out=scalar(d,'bTimeouted'))
    if call['stop'] and call['result'] != 0:
        return {**result,'first_gap':'dxgi_present_failed'}
    creation = only(call['surface'])
    key = surface(creation) if creation else None
    if not key or sum(r.provider == WIN and r.event == 201 and surface(r) == key for r in records) != 1:
        return {**result,'first_gap':'unique_win32k_surface'}
    result.update(surface_key=list(key), surface_event=creation.ordinal)
    update = only(r for r in records if r.ordinal > creation.ordinal and r.provider == DWM and
                  r.event == 196 and surface(r) == key)
    if not update:
        return {**result,'first_gap':'dwm_surface_update'}
    result['dwm_event'] = update.ordinal
    identity = r12.dwm_identity(capture, update.pid)['status']
    result['dwm_identity'] = identity
    if identity not in ('same_dwm_lifetime_brackets_probe', 'snapshot_only'):
        return {**result,'first_gap':'dwm_session_identity'}
    queue = compositor_packet(records, update)
    if not queue:
        return {**result,'first_gap':'dwm_output_queue'}
    result['dwm_output'] = queue
    if update.pid not in display:
        display[update.pid] = r12.display.inspect(xml, update.pid)['mpo_calls']
    output = only(c for c in display[update.pid] if not c['ambiguous'] and c['returned'] == '0x0' and
                  len(c['packets']) == 1 and c['packets'][0]['event'] == queue['queue_event'] and
                  len(c['planes']) == c['expected_planes'])
    if not output:
        return {**result,'first_gap':'dwm_output_mpo'}
    result['mpo_start'] = output['start']
    if len(output['planes']) != 1:
        return {**result,'first_gap':'unsupported_multi_plane_join'}
    exact = frame.get('statistics_present') == frame.get('expected') == frame.get('accepted')
    proof = select_etw(scheduler, output, frame.get('refresh') if exact else None,
                       frame.get('sync_qpc') if exact else None)
    if not proof:
        return {**result,'first_gap':'driver_present_id_in_etw'}
    result.update(etw=proof, dxgi_matched=exact and 'sync' in proof)
    if 'sync' not in proof:
        result['first_gap'] = 'matching_dxgi_and_vsync' if exact else 'output_vsync_in_etw'
    else:
        result['first_gap'] = None if exact else 'app_statistics_after_etw_vsync'
    return result


def report(capture, xml, requested=None):
    read = r12.read_text
    log = read(capture/'series.log')
    pid, tid, swap, frames = parse_probe(log)
    if pid != int(read(capture/'series.pid').strip()):
        raise ValueError('Probe PID mismatch')
    records = list(rows(xml))
    scheduler = list(read_xml(xml))
    calls = scopes(records, pid, tid, swap)
    begun = [i for i,f in frames.items() if 'present_begin' in f]
    if len(calls) != len(begun):
        raise ValueError('Incomplete log/ETW call coverage; ordinal pairing unavailable')
    per_frame = dict(zip(begun,calls))
    for i,c in per_frame.items():
        hr = frames[i].get('present_hr')
        if hr is not None and (not c['stop'] or c.get('result') != int(hr,16)):
            raise ValueError(f'Present return mismatch on frame {i}')
    gap = None
    if (capture/'first-gap.txt').exists():
        marker = dict(token.split('=',1) for token in read(capture/'first-gap.txt').strip().split())
        if (int(marker['pid']), int(marker['tid'])) != (pid,tid):
            raise ValueError('Gap marker belongs to different probe')
        gap = int(marker['frame'])
        if gap not in frames or int(marker['target']) != frames[gap]['expected']:
            raise ValueError('Gap marker frame inconsistent with probe log')
    shown = [i for i,f in frames.items() if f.get('statistics_present') == f['expected'] == f.get('accepted')]
    if requested is None:
        previous = [i for i in shown if gap is None or i < gap]
        selected = [previous[-1]] if previous else []
        if gap is not None:
            selected.append(gap)
    else:
        selected = list(dict.fromkeys(requested))
    display = {}
    ui = capture/'taskmgr.log'
    return dict(pid=pid,tid=tid,swap=hex(swap),frames_started=len(frames),shown=shown,
                taskmgr_events=read(ui).splitlines() if ui.exists() else [],
                series_complete=bool(re.search(r'(?m)^series complete .*hr=0x00000000',log)),
                gap=gap, gap_marker=marker if gap is not None else None,
                frames=[identify(i,frames[i],per_frame.get(i),records,scheduler,capture,xml,display)
                        for i in selected])


if __name__ == '__main__':
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('capture',type=Path,help='Result directory containing frame.etl and series.log')
    ap.add_argument('--etl',type=Path,help='Use the recorded boot ETL when it has a numbered filename')
    ap.add_argument('--frame',type=int,action='append',help='Override boundary selection with frame number(s)')
    args = ap.parse_args()
    capture = args.capture.resolve()
    with tempfile.TemporaryDirectory(prefix='elish-r13-') as tmp:
        xml, summary = (Path(tmp)/n for n in ('frame.xml','summary.txt'))
        etl = args.etl.resolve() if args.etl else capture/'frame.etl'
        subprocess.run(['tracerpt.exe',str(etl),'-o',str(xml),'-of','XML','-summary',
                        str(summary),'-y'],cwd=tmp,check=True,stdout=subprocess.DEVNULL)
        lost = re.search(r'Total\s+Events\s+Lost\s+(\d+)',r12.read_text(summary),re.I)
        if not lost or int(lost[1]):
            raise ValueError('ETW coverage unavailable or events lost')
        print(json.dumps(report(capture,xml,args.frame),indent=2))
