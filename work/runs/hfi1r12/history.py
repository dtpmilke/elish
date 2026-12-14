"""Read a single tracerpt XML and follow one queue packet's present-history token."""
import argparse
from dataclasses import dataclass
import json
from pathlib import Path
import xml.etree.ElementTree as ET


NS = '{http://schemas.microsoft.com/win/2004/08/events/event}'
DXGI = 'ca11c036-0102-4a2d-a6ad-f03cfed5d3c9'
DXGK = '802ec45a-1e99-4b83-9920-87c98277ba9d'
DWM = '9e9bba3c-2e38-40cb-99f4-9e8281425164'
DEFAULT_XML = Path(__file__).resolve().parents[1] / 'hfi1r11/live/disk-frame.xml'


@dataclass
class Record:
    row: int
    provider: str
    event: int
    pid: int
    tid: int
    data: dict

    def number(self, field):
        text = self.data.get(field, '')
        if text.lower() in ('false', 'true'):
            return int(text.lower() == 'true')
        try:
            return int(text, 16 if text.lower().startswith('0x') else 10)
        except ValueError:
            return None

    def ref(self):
        return {'row': self.row, 'id': self.event, 'pid': self.pid, 'tid': self.tid}


def read(xml):
    parser = ET.iterparse(xml, events=('start', 'end'))
    _, root = next(parser)
    ordinal = 0
    for action, el in parser:
        if action != 'end' or el.tag != NS+'Event':
            continue
        ordinal += 1
        system = el.find(NS+'System')
        provider = system.find(NS+'Provider').get('Guid', '').strip('{}').lower()
        event = int(system.findtext(NS+'EventID'))
        if ((provider == DXGI and event in (42, 43, 55, 56)) or
                (provider == DXGK and event in (171, 172, 173, 178, 180, 215, 252)) or provider == DWM):
            execution = system.find(NS+'Execution')
            if execution is not None:
                data = {node.get('Name'): node.text.strip() for node in el.findall(NS+'EventData/'+NS+'Data')
                        if node.text}
                yield Record(ordinal, provider, event, int(execution.get('ProcessID')),
                             int(execution.get('ThreadID')), data)
        el.clear()
        root.remove(el)


def only(items):
    return items[0] if len(items) == 1 else None


def retrieval_scope(events, retired):
    """Check whether the exact retirement lies inside a Dwm-Core history retrieval."""
    thread = [e for e in events if (e.pid,e.tid) == (retired.pid,retired.tid)
              and e.provider == DWM and e.event in (63,64,65)]
    scopes = [e for e in thread if e.event in (63,65)]
    before = next((e for e in reversed(scopes) if e.row < retired.row), None)
    after = next((e for e in scopes if e.row > retired.row), None)
    if not before or before.event != 63 or not after or after.event != 65:
        return None
    # A batch can contain multiple GetPresentHistory calls. Attribute only a
    # single successful fetch with a single token and the corresponding total.
    fetches = [e for e in thread if before.row < e.row < after.row and e.event == 64]
    tokens = [e for e in events if before.row < e.row < after.row and e.provider == DXGK
              and e.event == 173 and (e.pid,e.tid) == (retired.pid,retired.tid)]
    if (len(fetches) != 1 or fetches[0].row <= retired.row or fetches[0].number('hr') != 0
            or fetches[0].number('cTokenCount') != 1 or after.number('cTotalTokenCount') != 1
            or tokens != [retired]):
        return None
    return {'begin':before.row,'retire':retired.row,'fetch':fetches[0].row,'end':after.row}


def correlate(events, pid, swapchain, sequence):
    events = list(events)
    report = {'pid': pid, 'swapchain': hex(swapchain), 'sequence': sequence,
              'input_in_output_mpo': 'no_per_frame_composition_link_in_history_events'}
    calls = []
    for call in events:
        if not (call.provider == DXGI and call.event == 42 and call.pid == pid
                and call.number('pIDXGISwapChain') == swapchain and call.number('Flags') == 0):
            continue
        boundary = next((e for e in events if e.row > call.row and (e.pid,e.tid) == (pid,call.tid)
                         and e.provider == DXGI and e.event in (42,43)), None)
        if boundary is None or boundary.event != 43 or boundary.number('Result') != 0:
            continue
        scoped = [e for e in events if call.row < e.row < boundary.row
                  and e.provider == DXGK and (e.pid,e.tid) == (pid,call.tid)]
        for packet in scoped:
            if packet.event == 178 and packet.number('SubmitSequence') == sequence and packet.number('bPresent') == 1:
                calls.append((call, boundary, scoped, packet))
    if len(calls) != 1:
        return {**report, 'status': 'missing_or_ambiguous_present_packet'}
    call, end, scoped, packet = calls[0]
    selected = only([e for e in scoped if e.event in (171,215) and e.row < packet.row])
    packet_key = [packet.number(k) for k in ('hContext','SubmitSequence','pQueuePacket','PacketType')]
    stop = only([e for e in events if e.provider == DXGK and e.event == 180 and e.row > packet.row
                 and [e.number(k) for k in ('hContext','SubmitSequence','pQueuePacket','PacketType')] == packet_key])
    report.update(call=call.ref(), returned=end.ref(), packet=packet.ref())
    if None not in packet_key and stop:
        report.update(queue_stop=stop.ref(), preempted=stop.number('bPreempted'), timed_out=stop.number('bTimeouted'))
    if not selected or not selected.number('Token'):
        return {**report, 'status':'missing_or_ambiguous_history_start'}
    token = selected.number('Token')
    model, data = selected.number('Model'), selected.number('TokenData')
    if model is None or data is None:
        return {**report, 'status':'missing_history_fields'}
    report.update(history_start=selected.ref(), token=hex(token), model=model, token_data=data)
    # Addresses are recycled. Never select a retirement from a subsequent lifetime.
    lifetime = [e for e in events if e.row > selected.row and e.provider == DXGK
                and e.event in (171,172,173,215) and e.number('Token') == token]
    next_use = next((e for e in lifetime if e.event in (171,215)), None)
    if next_use:
        report['next_token_use'] = next_use.ref()
        lifetime = [e for e in lifetime if e.row < next_use.row]
    propagated = only([e for e in lifetime if e.event == 172 and e.row > packet.row])
    retired = only([e for e in lifetime if e.event == 173])
    if not propagated:
        return {**report, 'status': 'propagation_unresolved'}
    report['propagated'] = propagated.ref()
    if not (retired and retired.row > propagated.row and retired.number('Model') == model
            and retired.number('TokenData') == data and (retired.number('TokenSize') or 0) > 0
            and retired.number('VmBusChannel') == 0):
        return {**report, 'status': 'retirement_unresolved'}
    report.update(status='history_retired', retired=retired.ref(), retired_token_size=retired.number('TokenSize'),
                  dwm_provider_in_consumer=any(e.provider == DWM and e.pid == retired.pid for e in events),
                  dwm_single_token_fetch=retrieval_scope(events,retired))
    planes = [e for e in events if e.provider == DXGK and e.event == 252 and e.pid == retired.pid]
    report['consumer_mpo_plane_rows'] = [e.row for e in planes]
    first = next((e for e in planes if e.row > retired.row), None)
    if first:
        report['first_subsequent_plane'] = dict(**first.ref(), source=first.number('VidPnSourceId'),
                layer=first.number('LayerIndex'), allocation=first.data.get('hAllocation'))
    return report


def analyze(xml, pid, swapchain, sequence):
    return correlate(read(xml), pid, swapchain, sequence)


if __name__ == '__main__':
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument('xml', type=Path, nargs='?', default=DEFAULT_XML)
    cli.add_argument('--pid', type=int, default=5696)
    cli.add_argument('--swapchain', type=lambda x:int(x,0), default=0x176f41f1520)
    cli.add_argument('--sequence', type=lambda x:int(x,0), default=5)
    args = cli.parse_args()
    print(json.dumps(analyze(args.xml, args.pid, args.swapchain, args.sequence), indent=2))
