"""Correlate r11 callback records from one boot and, optionally, its DxgKrnl XML.

The ETW bridge uses an adapter create/rundown mapping and the complete 64-bit
per-plane PresentId of event 386. The scheduler hContext and its sequence have
no proven identity with the driver's hContext and SubmissionFenceId here.
"""
import argparse
from collections import defaultdict
from dataclasses import dataclass
import json
from pathlib import Path
import re
import xml.etree.ElementTree as ET

from frame import NS, PROVIDER, numbers, one


@dataclass
class Record:
    line: int
    kind: str
    fields: dict

    def key(self, names):
        return tuple(self.fields[name] for name in names.split())


FIELDS = {
    "SUBMIT": "adapter arg ctx fence node engine src flags thread",
    "DISPATCH": "adapter arg ctx fence node engine src flags thread sent",
    "SUBMIT_RET": "adapter arg ctx fence node engine src flags thread status",
    "FENCE_NOTIFY_A": "adapter device type fence node engine dest",
    "FENCE_NOTIFY_B": "adapter device type fence node engine dest",
    "FLIP_PLANE": "adapter arg source layer present index flags frame thread owner",
    "FLIP_CONTEXT": "adapter arg layer present context allocation frame thread owner",
    "FLIP_ROUTE": "display source target frame thread owner",
    "FLIP_RETURN": "adapter arg status frame thread owner",
    "FLIP_NOTIFY_ITEM": "adapter target index layer present frame thread owner",
    "FLIP_NOTIFY_CALL": "adapter device callback kind target count frame thread owner",
    "FLIP_NOTIFY_RETURN": "adapter kind frame thread owner",
}


def parse(text, owner=None):
    events = []
    owners = set()
    for line, raw in enumerate(text.splitlines(), 1):
        match = re.fullmatch(r'\s*(?:(?:[0-9a-f]+: )?kd>\s*)?R11-([A-Z_]+) (.*)', raw, re.I)
        if not match or match[1] not in FIELDS:
            continue
        kind = match[1]
        values = {}
        for token in match[2].split():
            key, sep, value = token.partition("=")
            if not sep or key in values or not re.fullmatch(r'[\da-fA-F`]+', value):
                raise ValueError(f"Invalid r11 field at line {line}")
            values[key] = int(value.replace("`", ""), 16)
        if not set(FIELDS[kind].split()).issubset(values):
            raise ValueError(f"Incomplete {kind} at line {line}")
        if "owner" in values:
            owners.add(values["owner"])
        events.append(Record(line, kind, values))
    if len(owners) > 1 or owner is not None and owners - {int(owner, 16)}:
        raise ValueError("KD trace contains a different run identifier")
    return events


def private_chains(events, callback):
    starts = [r for r in events if r.kind == "SUBMIT"]
    results = []
    dispatch_key = "adapter arg ctx thread fence node engine src flags"
    fence_key = "adapter fence node engine"
    for req in starts:
        f = req.fields
        end = next((s.line for s in starts if s.line > req.line and
                    s.key("adapter arg thread") == req.key("adapter arg thread")), float("inf"))
        body = [r for r in events if req.line < r.line < end and r.kind in ("DISPATCH","SUBMIT_RET")
                and r.key(dispatch_key) == req.key(dispatch_key)]
        rows = dict(submit=req.line, adapter=hex(f["adapter"]), context=hex(f["ctx"]), fence=hex(f["fence"]))
        mapped = [s for s in starts if s.key(fence_key) == req.key(fence_key)]
        if len(mapped) != 1:
            rows["status"] = "ambiguous_fence_reuse"
        elif len(body) != 2 or [b.kind for b in body] != ["DISPATCH","SUBMIT_RET"] or body[0].fields["sent"] != f["fence"]:
            rows["status"] = "dispatch_or_return_unresolved"
        elif body[1].fields["status"] & 0x80000000:
            rows["status"] = "submit_failed"
        else:
            hits = [r for r in events if r.kind.startswith("FENCE_NOTIFY_") and r.line > body[0].line
                    and r.key(fence_key) == req.key(fence_key) and r.fields["type"] == 1
                    and r.fields["dest"] == callback]
            rows.update(dispatch=body[0].line, returned=body[1].line,
                        notifications=[r.line for r in hits],
                        status="completion_callback" if len(hits) == 1 else "completion_unresolved")
        results.append(rows)
    return results


def flip_chains(events, callback):
    results = []
    for plane in (r for r in events if r.kind == "FLIP_PLANE" and r.fields["flags"] & 1):
        f = plane.fields
        req_key = "adapter arg frame thread owner"
        same_req = [r for r in events if r.line > plane.line and r.kind == "FLIP_RETURN"
                    and r.key(req_key) == plane.key(req_key)]
        row = dict(plane=plane.line, adapter=hex(f["adapter"]), source=f["source"],
                   layer=f["layer"], present=hex(f["present"]), index=f["index"])
        results.append(row)
        if not same_req:
            row["status"] = "flip_return_unobserved"
            continue
        ret = same_req[0]
        scope = [
            r for r in events if plane.line < r.line < ret.line and r.kind in ("FLIP_ROUTE","FLIP_CONTEXT","FLIP_PLANE")
            and r.key("frame thread owner") == plane.key("frame thread owner")]
        repeats = [r for r in scope if r.kind == "FLIP_PLANE" and r.fields["index"] <= f["index"]]
        routes = [r for r in scope if r.kind == "FLIP_ROUTE" and r.fields["source"] == f["source"]]
        context = [r for r in scope if r.kind == "FLIP_CONTEXT" and r.key("adapter arg layer present") == plane.key("adapter arg layer present")]
        row["returned"] = ret.line
        if repeats or len(routes) != 1 or ret.fields["status"] & 0x80000000:
            row["status"] = "route_or_accepted_request_unresolved"
            continue
        row.update(target=routes[0].fields["target"], route=routes[0].line)
        if len(context) == 1:
            row.update(context=hex(context[0].fields["context"]), allocation=hex(context[0].fields["allocation"]))
        siblings = [r for r in events if r.kind == "FLIP_PLANE" and
                    r.key("adapter source layer present") == plane.key("adapter source layer present")]
        submits = []
        for item in events:
            if (item.kind != "FLIP_NOTIFY_ITEM" or item.line <= plane.line or
                    item.fields["target"] != row["target"] or
                    item.key("adapter layer present") != plane.key("adapter layer present")):
                continue
            next_stop = [r for r in events if r.line > item.line and r.kind in
                         ("FLIP_NOTIFY_CALL","FLIP_NOTIFY_RETURN") and
                         r.key("adapter frame thread owner") == item.key("adapter frame thread owner")]
            if len(next_stop) < 2 or [r.kind for r in next_stop[:2]] != ["FLIP_NOTIFY_CALL","FLIP_NOTIFY_RETURN"]:
                continue
            call, done = next_stop[:2]
            if (call.fields["kind"] == done.fields["kind"] == 10 and
                    call.fields["callback"] == callback and call.fields["target"] == row["target"] and
                    item.fields["index"] < call.fields["count"] <= 10):
                # Every slot in the same callback must have one builder record.
                prior = max((r.line for r in events if r.line < call.line and
                             r.kind in ("FLIP_NOTIFY_CALL", "FLIP_NOTIFY_RETURN") and
                             r.key("adapter frame thread owner") == item.key("adapter frame thread owner")), default=0)
                group = [r for r in events if prior < r.line < call.line and r.kind == "FLIP_NOTIFY_ITEM" and
                         r.key("adapter frame thread owner") == item.key("adapter frame thread owner")]
                if ([r.fields["index"] for r in group] == list(range(call.fields["count"])) and
                        all(r.fields["target"] == row["target"] for r in group)):
                    submits.append((item.line, call.line, done.line))
        row.update(notifications=submits, status="ambiguous_present_reuse" if len(siblings) != 1 else
                   "notify_returned" if submits else "notify_unobserved")
    return results


def etw_rows(path):
    """Extract only supported producer schemas, with event ordinals of the original stream."""
    ordinal = 0
    parser = ET.iterparse(path, events=("start", "end"))
    _, root = next(parser)
    for action, el in parser:
        if action != "end" or el.tag != NS+"Event":
            continue
        ordinal += 1
        system = el.find(NS+"System")
        provider = system.find(NS+"Provider")
        if provider.get("Guid","").strip("{}").lower() == PROVIDER:
            kind = int(system.findtext(NS+"EventID"))
            if kind in (24,25,26,178,244,245,386):
                fields = defaultdict(list)
                for node in el.findall(NS+"EventData/"+NS+"Data"):
                    if node.text and node.text.strip():
                        fields[node.get("Name")].append(node.text)
                yield ordinal, kind, fields
        el.clear()
        root.remove(el)


def bridge(segments, rows, seq):
    """The complete format of 386 ties a scheduler sequence to each MPO PresentId."""
    maps = defaultdict(set)
    retired = set()
    starts, planes = [], []
    for at, kind, d in rows:
        if kind in (178,244,245) and not d.get("SubmitSequence"):
            return []
        if kind == 25:
            if not d.get("pDxgAdapter"):
                return []
            retired.add(one(d,"pDxgAdapter"))
        elif kind in (24,26):
            if d.get("pMiniportContext") and d.get("pDxgAdapter"):
                maps[one(d,"pDxgAdapter")].add(one(d,"pMiniportContext"))
        elif kind in (178,244,245) and one(d,"SubmitSequence") == seq:
            starts.append((at, kind, one(d,"bPresent") if kind == 178 else 0))
        elif kind == 386 and d.get("FlipSubmitSequence") and one(d,"FlipSubmitSequence") == seq and not one(d,"FlipDoNotFlip"):
            layers, ids = numbers(d,"LayerIndex"), numbers(d,"PresentId")
            if len(layers) != len(ids) or len(ids) != one(d,"PlaneCount"):
                raise ValueError(f"Incomplete MPO3 arrays at ETW record {at}")
            for index, (layer, present) in enumerate(zip(layers, ids)):
                planes.append((at, one(d,"pDxgAdapter"), one(d,"VidPnSourceId"), index, layer, present))
    if len(starts) != 1 or starts[0][1:] != (178,1) or not seq:
        return []
    matches = []
    for segment in segments:
        keys = [(at, dxg) for at, dxg, src, index, layer, pid in planes if
                at > starts[0][0] and dxg not in retired and maps[dxg] == {int(segment["adapter"],16)} and
                (src,index,layer,pid) == (segment["source"],segment["index"],segment["layer"],int(segment["present"],16))]
        if len(keys) == 1 and sum(1 for s in segments if all(s[k] == segment[k] for k in
                                  ("adapter","source","index","layer","present"))) == 1:
            matches.append(dict(kd_plane=segment["plane"], etw_mpo=keys[0][0], etw_submit=starts[0][0],
                                sequence=hex(seq), dxg_adapter=hex(keys[0][1])))
    return matches


def analyze(text, callback, owner=None, etw=None, sequence=None, *,
            driver_fence=None, driver_context=None, present_id=None, layer=None):
    events = parse(text, owner)
    private = private_chains(events, callback)
    display = flip_chains(events, callback)
    links = bridge(display, etw, sequence) if etw is not None else []
    selected_submit = [p["submit"] for p in private
                       if (driver_fence is None or int(p["fence"], 16) == driver_fence)
                       and (driver_context is None or int(p["context"], 16) == driver_context)]
    selected_display = [p["plane"] for p in display
                        if (present_id is None or int(p["present"], 16) == present_id)
                        and (layer is None or p["layer"] == layer)
                        and (etw is None or any(link["kd_plane"] == p["plane"] for link in links))]
    return dict(private_submissions=private, display_planes=display,
                etw_to_display=links,
                selected_submit_line=selected_submit[0] if len(selected_submit) == 1 else None,
                selected_mpo_line=selected_display[0] if len(selected_display) == 1 else None,
                private_submit_to_display="unresolved_no_shared_per_frame_id")


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("log", type=Path)
    ap.add_argument("--notify-callback", required=True, type=lambda x:int(x,0),
                    help="resolve dxgkrnl!DxgNotifyInterruptCB in this boot")
    ap.add_argument("--owner")
    ap.add_argument("--etw-xml", type=Path)
    ap.add_argument("--sequence", type=lambda x:int(x,0))
    for name in ("driver-fence", "driver-context", "present-id", "layer"):
        ap.add_argument("--"+name, type=lambda x:int(x,0))
    opts=ap.parse_args()
    if bool(opts.etw_xml) != (opts.sequence is not None):
        ap.error("--etw-xml and --sequence must be supplied together")
    print(json.dumps(analyze(opts.log.read_text(encoding="utf-8-sig"), opts.notify_callback, opts.owner,
                             etw_rows(opts.etw_xml) if opts.etw_xml else None, opts.sequence,
                             driver_fence=opts.driver_fence, driver_context=opts.driver_context,
                             present_id=opts.present_id, layer=opts.layer), indent=2))
