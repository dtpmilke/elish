"""Follow the single probe Present in one capture directory; an XML override must be from its ETL."""
import argparse
from hashlib import sha256
import json
from pathlib import Path
import re
import subprocess
import tempfile

import compositor
import display
import history
from frame import analyze as analyze_scheduler, read_xml


def read_text(path):
    raw = path.read_bytes()
    encoding = 'utf-16' if raw.startswith((b'\xff\xfe', b'\xfe\xff')) else 'utf-8-sig'
    return raw.decode(encoding)


def probe_keys(capture):
    log = read_text(capture/'oneframe.log')
    pid = int(read_text(capture/'oneframe.pid').strip())
    ids = re.findall(r'(?m)^pid=([a-f\d]+)\s', log, re.I)
    swaps = re.findall(r'(?m)^swap=([a-f\d]+)\s', log, re.I)
    if len(ids) != 1 or int(ids[0], 16) != pid or len(swaps) != 1:
        raise ValueError('Incomplete one-frame log or PID mismatch')
    return pid, int(swaps[0], 16)


def dwm_identity(capture, pid):
    metadata = capture/'started.json'
    if not metadata.exists():
        return {'status':'no_run_process_snapshot'}
    desktop = json.loads(read_text(metadata))['desktop_session']
    matches = {}
    for which in ('before','after'):
        file = capture/f'dwm-{which}.json'
        if not file.exists():
            continue
        rows = [r for r in json.loads(read_text(file)) if r['pid'] == pid and
                r['session'] == desktop and r['image'].lower() == 'dwm']
        if len(rows) == 1:
            matches[which] = rows[0]
    if len(matches) == 2 and matches['before']['start_utc'] and matches['before']['start_utc'] == matches['after']['start_utc']:
        status = 'same_dwm_lifetime_brackets_probe'
    elif matches:
        status = 'snapshot_only'
    else:
        status = 'identity_unresolved'
    return dict(status=status, matches=matches)


def analyze(capture, xml, *, kd_text=None, callback=None, owner=None):
    pid, swap = probe_keys(capture)
    scheduler = analyze_scheduler(read_xml(xml), pid=pid)
    result = dict(pid=pid, swapchain=hex(swap), scheduler=scheduler)
    calls = scheduler['app_calls']
    if (scheduler['presents'] != 1 or len(calls) != 1 or calls[0].get('result') != '0x0'
            or int(calls[0]['swapchain'],16) != swap):
        return {**result, 'first_gap':'one_successful_present_with_one_scoped_packet'}
    seq = int(scheduler['frame']['submit_sequence'], 16)
    trail = history.analyze(xml, pid, swap, seq)
    surface = compositor.analyze(xml, pid, swap, seq)
    result.update(sequence=seq, history=trail, surface=surface)
    retirement = trail.get('retired')
    updates = surface.get('dwm_updates', [])
    if not retirement and len(updates) != 1:
        return {**result, 'first_gap':trail['status']}
    consumer = retirement['pid'] if retirement else None
    if retirement:
        result['history_consumer_identity'] = dwm_identity(capture, consumer)
    output = None
    if len(updates) == 1:
        output = updates[0].get('output_present_in_process_frame')
    # Scheduling a composition can happen in a different process from retiring its history.
    output_pid = updates[0]['pid'] if len(updates) == 1 else consumer
    observed = display.inspect(xml, output_pid, output_queue_line=output['queue_event'] if output else None,
                               kd_text=kd_text, callback=callback, owner=owner)
    result['display'] = observed
    if not retirement:
        gap = trail['status']
    elif not updates:
        gap = surface['status']
    elif output is None:
        gap = 'unique_compositor_output_for_surface'
    elif observed['selected_output'] is None:
        gap = 'mpo_call_for_compositor_output'
    elif not observed['etw_to_qcdx']:
        gap = 'miniport_plane_for_compositor_output'
    else:
        gap = 'check_plane_notification_status'
    return {**result, 'first_gap':gap}


def decode(capture, *, kd_text=None, callback=None, owner=None):
    with tempfile.TemporaryDirectory(prefix='elish-r12-') as temporary:
        folder = Path(temporary)
        xml, summary = folder/'events.xml', folder/'summary.txt'
        etl = (capture/'frame.etl').resolve()
        conversion = subprocess.run(['tracerpt.exe',str(etl),'-of','XML','-o',str(xml),
                                     '-summary',str(summary),'-y'], cwd=folder, capture_output=True)
        if conversion.returncode:
            raise RuntimeError(f'tracerpt failed with {conversion.returncode}')
        result = analyze(capture, xml, kd_text=kd_text, callback=callback, owner=owner)
        raw = summary.read_bytes()
        encoding = 'utf-16' if raw.startswith((b'\xff\xfe',b'\xfe\xff')) else 'ascii'
        text = raw.decode(encoding, errors='replace')
        lost = re.search(r'Total\s+Events\s+Lost\s+(\d+)', text, re.I)
        result['events_lost_reported'] = int(lost[1]) if lost else None
        result['etl_sha256'] = sha256(etl.read_bytes()).hexdigest()
        return result


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('capture', type=Path)
    parser.add_argument('--xml', type=Path)
    parser.add_argument('--kd-log', type=Path)
    parser.add_argument('--callback', type=lambda v:int(v,0))
    parser.add_argument('--owner')
    args = parser.parse_args()
    if bool(args.kd_log) != bool(args.callback):
        parser.error('Supply the KD log and resolved callback from the same run together')
    opts = dict(kd_text=read_text(args.kd_log) if args.kd_log else None,
                callback=args.callback, owner=args.owner)
    report = analyze(args.capture,args.xml,**opts) if args.xml else decode(args.capture,**opts)
    print(json.dumps(report, indent=2))
