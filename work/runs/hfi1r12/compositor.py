"""Follow a scoped application Present through Win32k and Dwm-Core in one tracerpt XML."""
import argparse
from collections import Counter
from dataclasses import dataclass
import json
from pathlib import Path
import struct
import xml.etree.ElementTree as ET


NS = '{http://schemas.microsoft.com/win/2004/08/events/event}'
DXGI = 'ca11c036-0102-4a2d-a6ad-f03cfed5d3c9'
DXGK = '802ec45a-1e99-4b83-9920-87c98277ba9d'
WIN = '8c416c79-d49b-4f01-a467-e56d3aa8234c'
DWM = '9e9bba3c-2e38-40cb-99f4-9e8281425164'
IDS = {DXGI: {42, 43}, DXGK: {178}, WIN: {201, 301}, DWM: {10, 12, 15, 16, 64, 196}}


@dataclass
class Row:
    ordinal: int
    provider: str
    event: int
    pid: int
    tid: int
    values: dict


def integer(text):
    text = text.strip().lower()
    if text in ('true', 'false'):
        return int(text == 'true')
    return int(text, 16 if text.startswith('0x') else 10)


def rows(path):
    stream = ET.iterparse(path, events=('start','end'))
    _, root = next(stream)
    ordinal = 0
    for action, el in stream:
        if action != 'end' or el.tag != NS+'Event':
            continue
        ordinal += 1
        system = el.find(NS+'System')
        guid = system.find(NS+'Provider').get('Guid','').strip('{}').lower()
        event = int(system.findtext(NS+'EventID'))
        if event in IDS.get(guid, ()):
            vals = {}
            data = el.find(NS+'EventData')
            if data is not None:
                for field in data.iter(NS+'Data'):
                    try:
                        vals[field.get('Name')] = integer(field.text or '')
                    except ValueError:
                        continue
            if guid == DWM and event == 196 and 'luidSurface' not in vals:
                if 'lowpart' in vals and 'highpart' in vals:
                    vals['luidSurface'] = (vals['highpart'] << 32) | vals['lowpart']
                elif system.findtext(NS+'Version') == '0':
                    # Old and current manifests share the LUID/BindId/PresentCount
                    # prefix. tracerpt leaves the 88-byte legacy variant as EventPayload.
                    raw = bytes.fromhex(el.findtext(NS+'ProcessingErrorData/'+NS+'EventPayload')
                                        or el.findtext(NS+'BinaryEventData') or '')
                    if len(raw) in (88, 92):
                        vals['luidSurface'], vals['bindId'], vals['PresentCount'] = struct.unpack_from('<QQQ', raw)
            elif guid == WIN and event == 301 and not vals and system.findtext(NS+'Version') == '0':
                # Legacy 64-bit v0 has a 32-bit PresentCount and no EarlyComposition.
                # The v1 manifest on the analysis host cannot decode it.
                raw = bytes.fromhex(el.findtext(NS+'BinaryEventData') or '')
                if len(raw) == 52:
                    _, _, count, _, state, _, _, luid, bind = struct.unpack('<QIIQIIIQQ',raw)
                    vals.update(PresentCount=count, NewState=state, CompositionSurfaceLuid=luid, BindId=bind)
            run = system.find(NS+'Execution')
            if run is not None:
                yield Row(ordinal, guid, event, int(run.get('ProcessID')), int(run.get('ThreadID')), vals)
        el.clear()
        root.remove(el)


def surface(row):
    fields = ('luidSurface','PresentCount','bindId') if row.provider == DWM else (
        'CompositionSurfaceLuid','PresentCount','BindId')
    vals = tuple(row.values.get(name) for name in fields)
    return vals if None not in vals and vals[0] else None


def compositor_packet(records, update):
    """Find a same-thread output present bracketed inside the same DWM process-frame."""
    thread = [r for r in records if (r.pid, r.tid) == (update.pid,update.tid)]
    spans = []
    start = None
    for row in thread:
        if row.provider != DWM or row.event not in (10,12):
            continue
        if row.event == 10:
            start = row.ordinal
        elif start is not None:
            if start < update.ordinal < row.ordinal:
                spans.append((start,row.ordinal))
            start = None
    if len(spans) != 1:
        return None
    start, end = spans[0]
    window = [r for r in thread if update.ordinal < r.ordinal < end]
    boundaries = [r for r in window if r.provider == DWM and r.event in (15,16)]
    if [r.event for r in boundaries] != [15,16]:
        return None
    enter, leave = boundaries
    packets = [r for r in window if enter.ordinal < r.ordinal < leave.ordinal and r.provider == DXGK
               and r.event == 178 and r.values.get('bPresent') == 1]
    if len(packets) != 1:
        return None
    values = packets[0].values
    if not values.get('hContext') or not values.get('SubmitSequence'):
        return None
    return dict(process_frame=[start,end], schedule_present=[enter.ordinal,leave.ordinal],
                queue_event=packets[0].ordinal, context=hex(values['hContext']), sequence=values['SubmitSequence'])


def correlate(records, pid, swapchain, sequence):
    records = list(records)
    coverage = Counter(f'{r.provider}/{r.event}' for r in records)
    result = dict(coverage=dict(coverage), status='app_scope_unresolved')
    starts = [r for r in records if r.pid == pid and r.provider == DXGI and r.event == 42
              and r.values.get('pIDXGISwapChain') == swapchain and r.values.get('Flags', 1) & 1 == 0]
    choices = []
    for start in starts:
        scope = []
        for row in records:
            if row.ordinal <= start.ordinal or (row.pid,row.tid) != (pid,start.tid):
                continue
            if row.provider == DXGI:
                if row.event == 43 and row.values.get('Result') == 0:
                    submits = [r for r in scope if r.provider == DXGK and r.event == 178 and
                               r.values.get('bPresent') == 1 and r.values.get('SubmitSequence') == sequence]
                    if len(submits) == 1:
                        choices.append((start,submits[0],row,scope))
                break
            scope.append(row)
    if len(choices) != 1:
        return result
    start, submit, stop, scope = choices[0]
    result['app_scope'] = dict(start=start.ordinal, submit=submit.ordinal, stop=stop.ordinal, tid=start.tid)
    creates = [r for r in scope if r.provider == WIN and r.event == 201]
    if len(creates) != 1 or surface(creates[0]) is None:
        result['status'] = 'win32k_surface_unobserved_or_ambiguous'
        return result
    create = creates[0]
    key = surface(create)
    same = [r for r in records if surface(r) == key]
    if sum(r.provider == WIN and r.event == 201 for r in same) != 1:
        result['status'] = 'win32k_surface_key_reused'
        return result
    result['win32k'] = dict(event=create.ordinal, luid=hex(key[0]), present_count=key[1], bind_id=hex(key[2]))
    result['states'] = [dict(event=r.ordinal, state=r.values.get('NewState')) for r in same
                        if r.provider == WIN and r.event == 301 and r.ordinal > create.ordinal]
    updates = [r for r in same if r.provider == DWM and r.event == 196 and r.ordinal > create.ordinal]
    result['dwm_updates'] = [dict(event=r.ordinal, pid=r.pid, tid=r.tid,
                                  output_present_in_process_frame=compositor_packet(records, r)) for r in updates]
    result['status'] = 'dwm_scheduled_surface_update' if updates else 'dwm_surface_update_unobserved'
    return result


def analyze(xml, pid, swapchain, seq):
    return correlate(rows(xml), pid, swapchain, seq)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('xml', type=Path)
    for field in ('pid','swapchain','sequence'):
        parser.add_argument('--'+field, type=lambda x:int(x,0), required=True)
    args = parser.parse_args()
    print(json.dumps(analyze(args.xml,args.pid,args.swapchain,args.sequence), indent=2))
