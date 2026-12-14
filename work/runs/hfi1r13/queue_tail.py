"""Reconstruct the observed scheduler tail of ONE frozen or on-disk ETW segment."""
import argparse
from collections import Counter
from datetime import datetime
import json
from pathlib import Path
import re
import subprocess
import sys
import tempfile
import xml.etree.ElementTree as ET

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'hfi1r11'))
from frame import NS, PROVIDER, one, read_xml

GAP_PROVIDER = 'c907307d-3a84-4f16-b826-e274b2a1fc61'
# Task names in the installed Microsoft-Windows-DxgKrnl provider manifest.
TDR = {540: 'TdrPayloadEngineTimeout', 541: 'TdrPayloadVSyncTimeout',
       547: 'TdrCaptureDumpStart', 548: 'TdrCaptureDumpFinish'}


def precedes(first, second):
    def stamp(row):
        utc = datetime.fromisoformat(row['time'].replace('Z', '+00:00'))
        if utc.tzinfo is None:
            raise ValueError('no time zone')
        fraction = re.search(r'\.(\d+)', row['time'])
        nanos = ((fraction[1] if fraction else '') + '000000000')[:9]
        return utc, int(nanos[6:])
    try:
        return first['ordinal'] < second['ordinal'] and stamp(first) < stamp(second)
    except (ValueError, TypeError, AttributeError):
        return False


def boundaries(xml):
    markers, recovery = [], []
    parser = ET.iterparse(xml, events=('start', 'end'))
    _, root = next(parser)
    ordinal = 0
    for action, node in parser:
        if action != 'end' or node.tag != NS + 'Event':
            continue
        ordinal += 1
        system = node.find(NS + 'System')
        guid = system.find(NS + 'Provider').get('Guid', '').strip('{}').lower()
        eid = int(system.findtext(NS + 'EventID'))
        if (guid == GAP_PROVIDER and eid == 0) or (guid == PROVIDER and eid in TDR):
            row = dict(ordinal=ordinal, pid=int(system.find(NS + 'Execution').get('ProcessID')),
                       time=system.find(NS + 'TimeCreated').get('SystemTime'), event=eid)
            if guid == PROVIDER:
                recovery.append(dict(row, task=TDR[eid]))
            else:
                text = None
                for item in node.iter():
                    value = (item.text or '').strip()
                    if value.startswith(('reason=', 'kd_resumed ')):
                        text = value
                        break
                    compact = ''.join(value.split())
                    if re.fullmatch(r'(?:[a-f\d]{2}){10,2048}', compact, re.I):
                        raw = bytes.fromhex(compact)
                        positions = [raw.find(prefix.encode('utf-16le')) for prefix in ('reason=', 'kd_resumed ')]
                        marker_start = next((pos for pos in positions if pos >= 0), -1)
                        if marker_start >= 0:
                            text = raw[marker_start:].decode('utf-16le', errors='replace').split('\0')[0].strip()
                            break
                markers.append(dict(row, payload=text))
        node.clear()
        root.remove(node)
    return markers, recovery


def summarize(events):
    queued, dma, completed_by_context = {}, {}, {}
    counts = Counter()
    opaque = Counter()
    orphan_stops = Counter()
    collisions = []
    timeouts = []
    for ordinal, eid, data in events:
        if eid not in (175, 176, 178, 180, 244, 245):
            continue
        counts[eid] += 1
        if not data.get('hContext'):
            opaque[eid] += 1
            continue
        context = hex(one(data, 'hContext'))
        if eid in (175, 176):
            key = (context, one(data, 'ulQueueSubmitSequence'), one(data, 'PacketType'),
                   one(data, 'uliSubmissionId' if eid == 175 else 'uliCompletionId'))
            if eid == 175:
                if key in dma:
                    collisions.append(dict(kind='dma', ordinals=[dma[key], ordinal]))
                dma[key] = ordinal
            elif key not in dma:
                orphan_stops[eid] += 1
            elif not one(data, 'bPreempted'):
                del dma[key]
            continue
        packet = hex(one(data, 'pQueuePacket'))
        sequence = one(data, 'SubmitSequence')
        key = (context, sequence, packet)
        if eid != 180:
            row = dict(context=context, sequence=sequence, packet=packet, start=ordinal,
                       pid=data['_execution'][0], tid=data['_execution'][1], submit_type=eid)
            if eid == 178:
                row.update(present=bool(one(data, 'bPresent')), dma_buffer=hex(one(data, 'hDmaBuffer')))
            if key in queued:
                collisions.append(dict(kind='queue', ordinals=[queued[key]['start'], ordinal]))
            queued[key] = row
            continue
        preempted, timed_out = one(data, 'bPreempted'), one(data, 'bTimeouted')
        if timed_out:
            timeouts.append(dict(context=context, sequence=sequence, packet=packet, stop=ordinal))
        if key not in queued:
            orphan_stops[eid] += 1
        elif not preempted:
            start = queued.pop(key)
            if not timed_out:
                completed_by_context[context] = dict(start, stop=ordinal)
    return dict(events=dict(counts), undecoded=dict(opaque), stops_without_start=dict(orphan_stops),
                key_collisions=collisions, timeouts=timeouts,
                queue_without_observed_terminal_stop=list(queued.values()),
                dma_without_observed_completion=[dict(context=c, queue_sequence=s, packet_type=t,
                     fence=f, start=at) for (c, s, t, f), at in dma.items()],
                last_observed_successful_queue_stop=list(completed_by_context.values()))


def from_xml(xml, expected_marker, run):
    events = [(n, eid, data) for n, eid, data in read_xml(xml) if eid in {175, 176, 178, 180, 244, 245}]
    data = summarize(events)
    marks, recovery = boundaries(xml)
    data.update(tdr_events=recovery, marker_status='no_reference_marker', marker_events=marks,
                resume_anchor_status='run_or_gap_not_bound')
    if expected_marker is None:
        return data
    pid = re.search(r'\bpid=(\d+)\b', expected_marker)
    if not pid:
        raise ValueError('first-gap reference has no PID')
    matches = [m for m in marks if m['pid'] == int(pid[1])
               and m['payload'] in (None, expected_marker)]
    if len(matches) != 1 or len([m for m in marks if m['pid'] == int(pid[1])]) != 1:
        data['marker_status'] = 'missing_or_ambiguous'
        return data
    mark, = matches
    data['marker_status'] = 'matched_payload' if mark['payload'] else 'unique_provider_event_for_pid'
    data['at_marker'] = summarize(e for e in events if e[0] <= mark['ordinal'])
    data['tdr_ordinals_before_marker'] = [r['ordinal'] for r in recovery if precedes(r, mark)]
    data['tdr_ordinals_after_marker'] = [r['ordinal'] for r in recovery if precedes(mark, r)]
    if run:
        resumes = [m for m in marks if m['payload'] == f'kd_resumed run={run}']
        data['resume_anchor_status'] = 'missing_or_ambiguous'
        if len(resumes) == 1 and precedes(mark, resumes[0]) and resumes[0]['pid'] != mark['pid']:
            resume = resumes[0]
            data['resume_anchor_status'] = 'matched_run_after_gap'
            data['resume_ordinal'] = resume['ordinal']
            data['tdr_between_gap_and_resume_order_unknown_relative_to_stop'] = [
                r['ordinal'] for r in recovery if precedes(mark, r) and precedes(r, resume)]
            data['tdr_observed_after_kd_resumed'] = [r['ordinal'] for r in recovery if precedes(resume, r)]
    return data


def analyze(path, expected_marker=None, run=None):
    if run and not re.fullmatch(r'[0-9a-f]{32}', run):
        raise ValueError('expected a lowercase r13 run identifier')
    if path.suffix.lower() == '.xml':
        return from_xml(path, expected_marker, run)
    if path.suffix.lower() != '.etl':
        raise ValueError('expected one ETL or tracerpt XML')
    with tempfile.TemporaryDirectory() as tmp:
        xml = Path(tmp) / 'queue.xml'
        summary = Path(tmp) / 'summary.txt'
        subprocess.run(['tracerpt.exe', str(path.resolve()), '-of', 'XML', '-o', str(xml),
                        '-summary', str(summary), '-y'], check=True, cwd=tmp, capture_output=True)
        data = from_xml(xml, expected_marker, run)
        raw = summary.read_bytes()
        log = raw.decode('utf-16' if raw.startswith((b'\xff\xfe', b'\xfe\xff')) else 'ascii', errors='replace')
        match = re.search(r'Total\s+Events\s+Lost\s+(\d+)', log, re.I)
        data['tracerpt_events_lost'] = int(match[1]) if match else None
        return data


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('trace', type=Path)
    parser.add_argument('--out', type=Path, required=True)
    parser.add_argument('--marker', type=Path, help='host first-gap.txt from this run')
    parser.add_argument('--run', help='session.json run ID used by the post-resume anchor')
    args = parser.parse_args()
    expected = args.marker.read_text(encoding='utf-8-sig').strip() if args.marker else None
    args.out.write_text(json.dumps(analyze(args.trace, expected, args.run), indent=2), encoding='utf-8')
