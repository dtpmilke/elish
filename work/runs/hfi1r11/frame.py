"""Follow one scheduler present in one DxgKrnl tracerpt XML file."""
import argparse
from collections import Counter, defaultdict
import json
from pathlib import Path
import re
import subprocess
import tempfile
import xml.etree.ElementTree as ET

PROVIDER = '802ec45a-1e99-4b83-9920-87c98277ba9d'
DXGI = 'ca11c036-0102-4a2d-a6ad-f03cfed5d3c9'
NS = '{http://schemas.microsoft.com/win/2004/08/events/event}'
IDS = {17, 116, 175, 176, 178, 179, 180, 244, 245, 259, 273, 382, 386}


def read_xml(path):
    """Skip unrelated providers. Keep event ordinals to locate original records."""
    ordinal = 0
    parser = ET.iterparse(path, events=('start','end'))
    _, root = next(parser)
    if root.tag != 'Events':
        raise ValueError('Expected tracerpt Events document')
    for direction, element in parser:
        if direction != 'end':
            continue
        if element.tag != NS+'Event':
            continue
        ordinal += 1
        system = element.find(NS+'System')
        provider = system.find(NS+'Provider')
        guid = provider.get('Guid', '').strip('{}').lower()
        if guid in (PROVIDER, DXGI):
            event = int(system.findtext(NS+'EventID'))
            if (guid == PROVIDER and event in IDS) or (guid == DXGI and event in (42, 43)):
                data = defaultdict(list)
                for item in element.findall('.//'+NS+'EventData/'+NS+'Data'):
                    if item.text:
                        if item.text.strip():
                            data[item.get('Name')].append(item.text)
                execution = system.find(NS+'Execution')
                if execution is not None:
                    data['_execution'] = (int(execution.get('ProcessID')), int(execution.get('ThreadID')))
                yield ordinal, event, data
        element.clear()
        root.remove(element)


def numbers(data, key):
    tokens = []
    for entry in data.get(key, []):
        for word in re.split(r'[,;\s]+', entry.strip().strip('[]{}')):
            if word.lower() in ('true', 'false'):
                tokens.append(int(word.lower() == 'true'))
            elif re.fullmatch(r'0[xX][0-9a-fA-F]+|[0-9]+', word):
                tokens.append(int(word, 16 if word.lower().startswith('0x') else 10))
            else:
                raise ValueError(f'Unsupported {key} encoding: {entry!r}')
    return tokens


def one(data, key):
    values = numbers(data, key)
    if len(values) != 1:
        raise ValueError(f'Expected one {key}, got {values!r}')
    return values[0]


def analyze(records, ctx=None, seq=None, pid=None):
    starts = defaultdict(list)
    dma = defaultdict(list)
    flips = defaultdict(list)
    sync = defaultdict(list)
    counts = Counter()
    opaque = Counter()
    active_present = {}
    scoped = {}
    app_calls = []
    for ordinal, event, d in records:
        counts[event] += 1
        d = d.copy()
        execution = d.pop('_execution', None)
        if not d:
            opaque[event] += 1
            continue
        if event == 42:
            if execution and not one(d, 'Flags') & 1:
                call = dict(start=ordinal, pid=execution[0], tid=execution[1],
                            swapchain=hex(one(d, 'pIDXGISwapChain')))
                active_present[execution] = call
                if execution[0] == pid:
                    app_calls.append(call)
            continue
        if event == 43:
            call = active_present.pop(execution, None)
            if call:
                call.update(stop=ordinal, result=hex(one(d, 'Result')))
            continue
        if event in (178, 244, 245):
            s = one(d, 'SubmitSequence')
            starts[s].append((ordinal, one(d, 'hContext'), event == 178 and one(d, 'bPresent') == 1))
            if execution in active_present:
                scoped[ordinal] = active_present[execution]
        elif event in (175, 176):
            key = (one(d, 'hContext'), one(d, 'ulQueueSubmitSequence'))
            dma[key].append((ordinal, event, one(d, 'PacketType'),
                             one(d, 'uliSubmissionId' if event == 175 else 'uliCompletionId'),
                             event == 176 and one(d, 'bPreempted') != 0))
        elif event in (116, 259, 386, 17, 273, 382):
            if event == 386 and (not d.get('FlipSubmitSequence') or one(d, 'FlipDoNotFlip')):
                continue
            raw = numbers(d, 'FlipFenceId' if event == 17 else 'FlipSubmitSequence')
            if event in (273, 382) and one(d, 'FlipEntryCount') != len(raw):
                raise ValueError(f'Incomplete sync array at event {ordinal}')
            if event not in (273, 382) and len(raw) != 1:
                raise ValueError(f'Invalid flip sequence at event {ordinal}')
            for fence in raw:
                s = fence if event in (116, 386) else fence >> 32
                if s:
                    table = sync if event in (17, 273, 382) else flips
                    table[s].append((ordinal, one(d, 'pDxgAdapter'), one(d, 'VidPnSourceId'), fence, event))

    candidates = []
    for s, group in starts.items():
        for start, context, present in group:
            if not present or (ctx is not None and ctx != context) or (seq is not None and seq != s):
                continue
            scope = scoped.get(start)
            if pid is not None and (not scope or scope['pid'] != pid):
                continue
            frame = dict(submit_event=start, context=hex(context), submit_sequence=hex(s), dxgi_present=scope)
            packets = [e for e in dma[context, s] if e[0] > start]
            submitted = [e for e in packets if e[1] == 175]
            completed = []
            for at, _, kind, fence, _ in submitted:
                matches = [e for e in packets if e[1] == 176 and e[0] > at and
                           e[2:4] == (kind, fence) and not e[4]]
                if len(matches) == 1 and sum(p[2:4] == (kind, fence) for p in submitted) == 1:
                    completed.append(dict(fence=hex(fence), start=at, stop=matches[0][0]))
            requests = [e for e in flips[s] if e[0] > start]
            outputs = {(e[1], e[2]) for e in requests}
            packed = {e[3] for e in requests if e[4] == 259}
            acks = [a[0] for a in sync[s] if any(
                r[0] < a[0] and r[1:3] == a[1:3]
                and (not packed or a[3] in packed)
                for r in requests)]
            frame.update(dma_starts=[p[0] for p in submitted], completed_dma=completed,
                         flip_requests=[r[0] for r in requests], sync_events=sorted(set(acks)))
            if len(group) != 1 or s == 0:
                # A flip payload has no hContext. It cannot disambiguate a reused sequence.
                frame.update(flip_requests=[], sync_events=[])
                if sum(other == context for _, other, _ in group) > 1:
                    frame.update(dma_starts=[], completed_dma=[])
                status = 'ambiguous_sequence'
            elif any(opaque[i] for i in (178, 244, 245)):
                status = 'submit_coverage_incomplete'
            elif len(outputs) > 1 or len(packed) > 1:
                status = 'ambiguous_output'
            elif not submitted:
                status = 'dma_submit_unobserved'
            elif len(completed) != len(submitted):
                status = 'dma_completion_unobserved'
            elif not requests:
                status = 'flip_request_unobserved'
            elif not acks:
                status = 'sync_confirmation_unobserved'
            elif max(p['stop'] for p in completed) >= min(acks):
                status = 'completion_order_unresolved'
            else:
                status = 'confirmed_in_window'
            frame['status'] = status
            candidates.append(frame)
    candidates.sort(key=lambda f: f['submit_event'])
    incomplete = [f for f in candidates if f['status'] != 'confirmed_in_window']
    return dict(events=dict(counts), undecoded_events=dict(opaque), presents=len(candidates), app_calls=app_calls,
                statuses=dict(Counter(f['status'] for f in candidates)),
                selection='last incomplete present, otherwise last confirmed',
                frame=(incomplete or candidates or [None])[-1])


def analyze_file(path, ctx, seq, pid=None):
    if path.suffix.lower() == '.xml':
        return analyze(read_xml(path), ctx, seq, pid)
    if path.suffix.lower() != '.etl':
        raise ValueError('Supply one ETL or one tracerpt XML export')
    with tempfile.TemporaryDirectory(prefix='r11-frame-') as temp:
        xml = Path(temp)/'frame.xml'
        summary = Path(temp)/'summary.txt'
        result = subprocess.run(['tracerpt.exe', str(path.resolve()), '-of', 'XML', '-o', str(xml),
                                 '-summary', str(summary), '-y'], cwd=temp, capture_output=True)
        if result.returncode:
            raise ValueError('ETL conversion failed; preserve the original trace')
        report = analyze(read_xml(xml), ctx, seq, pid)
        raw = summary.read_bytes()
        txt = raw.decode('utf-16' if raw.startswith((b'\xff\xfe', b'\xfe\xff')) else 'ascii', errors='replace')
        lost = re.search(r'Total\s+Events\s+Lost\s+(\d+)', txt, re.I)
        report['events_lost'] = int(lost[1]) if lost else None
        return report


if __name__ == '__main__':
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('trace', type=Path)
    for field in ('context', 'sequence', 'pid'):
        ap.add_argument('--'+field, type=lambda value: int(value, 0))
    args = ap.parse_args()
    print(json.dumps(analyze_file(args.trace, args.context, args.sequence, args.pid), indent=2))
