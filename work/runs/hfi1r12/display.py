"""Audit compositor output, scheduler flip events and optional same-boot miniport evidence."""
import argparse
from collections import Counter
import json
from pathlib import Path
import sys
import xml.etree.ElementTree as ET

R11 = Path(__file__).resolve().parents[1] / "hfi1r11"
sys.path.insert(0, str(R11))
from frame import DXGI, PROVIDER, NS, one
import flip
import kd_chain


def inspect(xml, compositor_pid, *, output_queue_line=None, kd_text=None, callback=None, owner=None):
    """output_queue_line is the compositor's 178, previously linked to its composition.

    App submit sequence, token pointers, allocation recycling and event proximity
    are insufficient to select a compositor output. An omitted selector leaves
    all MPO calls as independent observations.
    """
    inventory = Counter()
    opaque = Counter()
    stats = Counter()
    active = {}
    calls = []
    timeouts = []
    parser = ET.iterparse(xml, events=("start", "end"))
    _, root = next(parser)
    ordinal = 0
    for action, el in parser:
        if action != "end" or el.tag != NS+"Event":
            continue
        ordinal += 1
        system = el.find(NS+"System")
        guid = system.find(NS+"Provider").get("Guid", "").strip("{}").lower()
        eid = int(system.findtext(NS+"EventID"))
        exec_info = system.find(NS+"Execution")
        pid = int(exec_info.get("ProcessID"))
        tid = int(exec_info.get("ThreadID"))
        if guid == PROVIDER:
            if el.find(NS+"BinaryEventData") is not None:
                opaque[f'{eid}v{system.findtext(NS+"Version")}'] += 1
            if eid in (17, 116, 252, 259, 273, 382, 386, 541):
                inventory[eid] += 1
        fields = {}
        for field in el.findall(NS+"EventData/"+NS+"Data"):
            if field.text and field.text.strip():
                fields.setdefault(field.get("Name"), []).append(field.text.strip())
        if guid == PROVIDER and eid == 541 and fields:
            timeouts.append(dict(event=ordinal, time=system.find(NS+"TimeCreated").get("SystemTime"),
                                 adapter=hex(one(fields, "pDxgAdapter")), source=one(fields, "VidPnSourceId"),
                                 layer=one(fields, "LayerIndex"), present_id=hex(one(fields, "PresentId"))))
        if pid == compositor_pid:
            if guid == DXGI and eid == 55:
                # Unmatched/nested start invalidates the earlier interval.
                if tid in active:
                    active[tid]["ambiguous"] = True
                call = dict(start=ordinal, tid=tid, planes=[], packets=[], returned=None,
                            ambiguous=(tid in active or not fields))
                calls.append(call)
                active[tid] = call
                if fields:
                    call.update(swapchain=hex(one(fields, "pIDXGISwapChain")), expected_planes=one(fields,"NumPlanes"))
            elif guid == DXGI and eid == 56 and tid in active:
                call = active.pop(tid)
                call["stop"] = ordinal
                call["returned"] = hex(one(fields, "Result")) if fields else None
            elif guid == DXGI and eid == 44 and fields and one(fields, "ReturnValue") == 0:
                stats[(one(fields, "PresentCount"), one(fields, "PresentRefreshCount"),
                       one(fields, "SyncRefreshCount"))] += 1
            elif guid == PROVIDER and tid in active and eid in (178,252):
                call = active[tid]
                if not fields:
                    call["ambiguous"] = True
                elif eid == 252:
                    call["planes"].append(dict(event=ordinal, layer=one(fields, "LayerIndex"),
                                                source=one(fields, "VidPnSourceId"), allocation=hex(one(fields, "hAllocation")),
                                                enabled=one(fields, "Enabled")))
                elif one(fields,"bPresent"):
                    call["packets"].append(dict(event=ordinal, context=hex(one(fields, "hContext")),
                                                sequence=one(fields, "SubmitSequence")))
        el.clear()
        root.remove(el)
    selected = [call for call in calls if not call["ambiguous"] and call["returned"] == "0x0" and
                len(call["planes"]) == call["expected_planes"] and len(call["packets"]) == 1 and
                call["packets"][0]["event"] == output_queue_line]
    links = []
    if kd_text is not None and callback is None:
        raise ValueError("Provide the callback address resolved in the KD capture's boot")
    if kd_text is not None and len(selected) == 1 and not any(
            key.split("v")[0] in {"24", "25", "26", "178", "244", "245", "386"} for key in opaque):
        seq = selected[0]["packets"][0]["sequence"]
        segments = kd_chain.flip_chains(kd_chain.parse(kd_text, owner), callback)
        for link in kd_chain.bridge(segments, kd_chain.etw_rows(xml), seq):
            plane = next(s for s in segments if s["plane"] == link["kd_plane"])
            if not any(p["enabled"] and (p["source"], p["layer"]) == (plane["source"], plane["layer"])
                       for p in selected[0]["planes"]):
                continue
            link["qcdx_status"] = plane["status"]
            if plane["status"] == "notify_returned":
                link["callback_lines"] = plane["notifications"]
            links.append(link)
    return dict(compositor_pid=compositor_pid, dxg_events=dict(inventory), dxg_binary_events=dict(opaque),
                mpo_calls=calls, statistics=[dict(present=p, present_refresh=r, sync_refresh=s, count=count)
                                            for (p,r,s),count in sorted(stats.items())],
                vsync_timeout=timeouts, selected_output=(selected[0]["start"] if len(selected)==1 else None),
                etw_to_qcdx=links, kd_supplied=kd_text is not None)


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("xml", type=Path, nargs="?", default=R11/"live/disk-frame.xml")
    ap.add_argument("--pid", type=int, default=10052)
    ap.add_argument("--queue-line", type=int)
    ap.add_argument("--kd", type=Path)
    ap.add_argument("--callback", type=lambda x:int(x,0))
    ap.add_argument("--owner")
    options = ap.parse_args()
    flip.verify()
    print(json.dumps(inspect(options.xml, options.pid, output_queue_line=options.queue_line,
                             kd_text=options.kd.read_text(encoding="utf-8-sig") if options.kd else None,
                             callback=options.callback, owner=options.owner), indent=2))
