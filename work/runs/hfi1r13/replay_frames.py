"""Replay the original single-frame r11/r12 ETLs and cross-check the miniport and VSync."""
import argparse
import hashlib
import json
from pathlib import Path
import re
import subprocess
import sys
import tempfile

HERE = Path(__file__).resolve().parent
RUNS = HERE.parent
sys.path.insert(0, str(RUNS / "hfi1r12"))
import analyze as r12
from compositor import WIN, DWM
from frame import read_xml, numbers, one
import kd_chain

HASHES = {
    "r11": "dcf28b0cef821c0449a3c380bab03ac62b50c4ccf3e940015c873a8f1031f1ac",
    "r12": "5bfc5e4d5cc49f4ce4f51d95cc2d7baa11dbb687bf9e042c589d6df047529ff6",
}


def only(items):
    items = list(items)
    return items[0] if len(items) == 1 else None


def scalar(data, key):
    values = numbers(data, key)
    return values[0] if len(values) == 1 else None


def select_etw(rows, output, refresh, qpc):
    """Restrict this join to one enabled plane and an unambiguous output submit."""
    pack = only(output['packets'])
    layer = only(output['planes'])
    if not pack or not layer or not layer['enabled']:
        return None
    seq = pack['sequence']
    submits = [i for i, e, d in rows if e in (178, 244, 245) and scalar(d, 'SubmitSequence') == seq]
    if submits != [pack['event']]:
        return None
    def same_layer(data):
        return scalar(data, 'VidPnSourceId') == layer['source'] and scalar(data, 'LayerIndex') == layer['layer']
    mpo = only((i, d) for i, e, d in rows if e == 386 and i > pack['event']
               and same_layer(d) and scalar(d, 'FlipSubmitSequence') == seq
               and scalar(d, 'PlaneCount') == 1 and scalar(d, 'FlipDoNotFlip') == 0)
    if not mpo:
        return None
    adapter = one(mpo[1], 'pDxgAdapter')
    present = one(mpo[1], 'PresentId')
    def same_source(data):
        return scalar(data, 'pDxgAdapter') == adapter and scalar(data, 'VidPnSourceId') == layer['source']
    allocation = only((i, d) for i, e, d in rows if e == 259 and i > mpo[0] and same_source(d)
                      and same_layer(d) and scalar(d, 'Enabled') == 1
                      and (scalar(d, 'FlipSubmitSequence') or 0) >> 32 == seq
                      and scalar(d, 'FlipPresentId') == one(mpo[1], 'FlipPresentId'))
    if not allocation:
        return None
    proof = dict(mpo=mpo[0], allocation_event=allocation[0], source=layer['source'], layer=layer['layer'],
                 present_id=hex(present), allocation=hex(one(allocation[1], 'FlipToDriverAllocation')),
                 sequence=seq, adapter=hex(adapter))
    vs = only((i, d) for i, e, d in rows if e == 17 and i > allocation[0] and same_source(d)
              and (refresh is None or scalar(d, 'FrameNumber') == refresh)
              and (qpc is None or scalar(d, 'FrameQPCTime') == qpc)
              and (scalar(d, 'FlipFenceId') or 0) >> 32 == seq)
    if vs:
        sync = only(i for i, e, d in rows if e == 273 and i > vs[0] and same_source(d)
                    and scalar(d, 'FrameNumber') == one(vs[1], 'FrameNumber') and scalar(d, 'FlipEntryCount') == 1
                    and numbers(d, 'FlipSubmitSequence') == [one(vs[1], 'FlipFenceId')]
                    and numbers(d, 'PresentIdOrPhysicalAddress').count(present) == 1)
        if sync:
            proof.update(vsync=vs[0], sync=sync, target=one(vs[1], 'VidPnTargetId'),
                         refresh=one(vs[1], 'FrameNumber'), sync_qpc=hex(one(vs[1], 'FrameQPCTime')))
    return proof


def select_kd(trace, meta, proof):
    records = kd_chain.parse(trace, meta['owner'])
    starts = [r for r in records if r.kind == 'FLIP_PLANE' and r.fields['present'] == int(proof['present_id'], 16)
              and r.fields['source'] == proof['source'] and r.fields['layer'] == proof['layer']]
    if len(starts) != 1:
        return None
    start = starts[0]
    # Include nested planes through the first matching return and every notification boundary.
    end = next((r.line for r in records if r.line > start.line and r.kind == 'FLIP_RETURN'
                and r.key('adapter arg frame thread owner') == start.key('adapter arg frame thread owner')), None)
    if not end:
        return None
    relevant = [r for r in records if start.line <= r.line <= end or
                (r.line > end and r.kind.startswith('FLIP_NOTIFY_'))]
    chain = only(r for r in kd_chain.flip_chains(relevant, int(meta['callback'], 16)) if r['plane'] == start.line)
    if not chain or chain['status'] != 'notify_returned' or chain.get('allocation') != proof['allocation']:
        return None
    if 'target' in proof and chain['target'] != proof['target']:
        return None
    by_line = {r.line:r for r in records}
    lines = trace.splitlines()
    for item, call, returned in chain['notifications']:
        if item <= end + 1:
            continue
        # The archived gated logger prints IRQ immediately before its single-plane item.
        irq = re.fullmatch(r'\s*R12-MPO_IRQ adapter=([\da-f]+) thread=([\da-f]+) frame=([\da-f]+) owner=([\da-f]+)\s*',
                           lines[item-2], re.I)
        if irq and tuple(int(v,16) for v in irq.groups()) == by_line[item].key('adapter thread frame owner'):
            return dict(plane=start.line, returned=end, irq=item-1, item=item, call=call,
                        callback_return=returned, callback=meta['callback'], reported_id=proof['present_id'])
    return None


def replay(name, xml, live):
    capture = live / 'result'
    capture_result = r12.analyze(capture, xml)
    history, surface = capture_result['history'], capture_result['surface']
    providers = r12.read_text(capture/'providers.txt').lower()
    log = r12.read_text(capture/'oneframe.log')
    accepted = re.search(r'(?m)^baseline=([0-9a-f]+) accepted=([0-9a-f]+)', log)
    stats = re.findall(r'(?m)^statistics_present=([0-9a-f]+) refresh=([0-9a-f]+) sync_qpc=([0-9a-f]+)', log)
    last = tuple(int(v,16) for v in stats[-1])
    outcome = dict(sequence=capture_result['sequence'], queue_stop=history.get('queue_stop'),
                   preempted=history.get('preempted'), timed_out=history.get('timed_out'),
                   fence1=bool(re.search(r'(?m)^pre-present fence 1 .* hr=0x00000000', log)),
                   history=history['status'], surface=surface['status'], statistics_count=last[0],
                   accepted=int(accepted[2],16), dwm_enabled=DWM in providers, win32k_enabled=WIN in providers)
    selection = capture_result['display']['selected_output']
    if selection is None:
        outcome['first_gap'] = capture_result['first_gap']
        return outcome
    output = next(r for r in capture_result['display']['mpo_calls'] if r['start'] == selection)
    update = only(surface['dwm_updates'])
    if not update or r12.dwm_identity(capture, update['pid'])['status'] != 'same_dwm_lifetime_brackets_probe':
        outcome['first_gap'] = 'dwm_identity'
        return outcome
    if last[0] != outcome['accepted'] or not re.search(r'(?m)^matching DXGI present statistics .* hr=0x00000000', log):
        outcome['first_gap'] = 'app_statistics'
        return outcome
    outcome.update(output=output['start'], queue=output['packets'][0]['event'], surface_key=surface['win32k'],
                   dwm_update=update['event'])
    proof = select_etw(list(read_xml(xml)), output, *last[1:])
    if not proof:
        outcome['first_gap'] = 'miniport_request_identity'
        return outcome
    meta = json.loads(r12.read_text(live/'meta.json'))
    kd = select_kd(r12.read_text(live/'trace.log'), meta, proof)
    outcome.update(etw=proof, kd=kd, first_gap='miniport_irq_or_notification' if not kd else
                   'vsync_for_app_statistics' if 'sync' not in proof else None)
    return outcome


def verify(name, outcome):
    expected = dict(fence1=True, sequence=5, preempted=0, timed_out=0, accepted=1, history='history_retired')
    expected.update(dict(first_gap='win32k_surface_unobserved_or_ambiguous', statistics_count=0, dwm_enabled=False,
                         win32k_enabled=False) if name == 'r11' else
                    dict(first_gap=None, statistics_count=1, dwm_enabled=True, win32k_enabled=True))
    if not outcome['queue_stop'] or any(outcome.get(k) != v for k,v in expected.items()):
        raise ValueError(f'{name} reference mismatch: {outcome}')
    if name == 'r12' and (outcome['etw']['present_id'], outcome['etw']['sequence'], outcome['kd']['reported_id'],
                          outcome['etw']['sync_qpc']) != ('0x2b5', 3647, '0x2b5', '0x2b12ca68a'):
        raise ValueError(f'{name} frame mismatch: {outcome}')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--out', type=Path)
    args = parser.parse_args()
    result = {}
    for name, reference in HASHES.items():
        live = RUNS / f'hfi1{name}' / 'live'
        etl = live/'result/frame.etl'
        digest = hashlib.sha256(etl.read_bytes()).hexdigest()
        if digest != reference:
            raise ValueError(f'{name} trace SHA-256 changed')
        with tempfile.TemporaryDirectory(prefix='elish-r13-') as tmp:
            xml = Path(tmp)/'events.xml'
            summary = Path(tmp)/'summary.txt'
            subprocess.run(['tracerpt.exe', str(etl), '-o', str(xml), '-of', 'XML', '-summary', str(summary), '-y'],
                           cwd=tmp, check=True, stdout=subprocess.DEVNULL)
            outcome = replay(name, xml, live)
            lost = re.search(r'Total\s+Events\s+Lost\s+(\d+)', r12.read_text(summary), re.I)
            if not lost or int(lost[1]) != 0:
                raise ValueError(f'{name}: event loss unknown or nonzero')
        verify(name, outcome)
        result[name] = dict(etl_sha256=digest, events_lost=0, **outcome)
    text = json.dumps(result, indent=2)
    if args.out:
        args.out.write_text(text+'\n', encoding='utf-8')
    print(text)


if __name__ == '__main__':
    main()
