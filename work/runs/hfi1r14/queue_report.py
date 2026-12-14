"""Describe scheduler and DMA progress at the first recorded DxgKrnl TDR event."""
import argparse
from collections import Counter, defaultdict
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import re
import subprocess
import sys
import tempfile
import xml.etree.ElementTree as ET

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "hfi1r13"))
from queue_tail import NS, PROVIDER, TDR

CONTEXT_IDS = {27, 28, 29, 30, 31, 32}
QUEUE_START = {178, 244, 245}
PACKET_IDS = {175, 176, 180} | QUEUE_START


def timestamp(value):
    stamp = datetime.fromisoformat(value.replace("Z", "+00:00"))
    if stamp.tzinfo is None:
        raise ValueError("Missing ETW time zone")
    fraction = re.search(r"\.(\d+)", value)
    nanos = int(((fraction[1] if fraction else "") + "000000000")[:9])
    return int(stamp.astimezone(timezone.utc).replace(microsecond=0).timestamp()) * 10**9 + nanos


def read_events(path, ids=PACKET_IDS | CONTEXT_IDS | TDR.keys() | {17}, clock_info=None):
    parser = ET.iterparse(path, events=("start", "end"))
    _, root = next(parser)
    if root.tag != "Events":
        raise ValueError("Expected tracerpt Events")
    ordinal = 0
    offsets = Counter()
    ordered_wall_clock = True
    previous = ""
    selected = []
    for action, el in parser:
        if action != "end" or el.tag != NS+"Event":
            continue
        ordinal += 1
        system = el.find(NS+"System")
        clock = system.find(NS+"TimeCreated").get("SystemTime")
        offset = re.search(r"(Z|[+-]\d\d:\d\d)$",clock)
        if not offset:
            raise ValueError("Missing ETW time zone")
        zone = offset[1]
        wall_clock = clock[:offset.start()]
        ordered_wall_clock = ordered_wall_clock and wall_clock >= previous
        previous = wall_clock
        offsets[zone] += 1
        event = int(system.findtext(NS+"EventID"))
        provider = system.find(NS+"Provider").get("Guid", "").strip("{}").lower()
        if provider == PROVIDER and event in ids:
            data = {}
            for node in el.findall(NS+"EventData/"+NS+"Data"):
                name, val = node.get("Name"), (node.text or "").strip()
                if val.lower() in ("true", "false"):
                    data[name] = int(val.lower() == "true")
                elif re.fullmatch(r"(?:0x[0-9a-f]+|\d+)", val, re.I):
                    data[name] = int(val, 16 if val.lower().startswith("0x") else 10)
            execution = system.find(NS+"Execution")
            pid = int(execution.get("ProcessID")) if execution is not None else None
            selected.append((wall_clock, zone, ordinal, event, pid, data))
        el.clear()
        root.remove(el)
    # tracerpt on r12 alternates +03:59 and +04:00 on isolated rows while
    # all local timestamps and successive VSync QPCs keep increasing.
    zones = [timestamp("2000-01-01T00:00:00"+zone) for zone in offsets]
    jitter = len(zones)==2 and max(zones)-min(zones)==60*10**9 and ordered_wall_clock
    baseline = next(iter(offsets), "Z")
    if clock_info is not None:
        clock_info.update(offset_counts=dict(offsets), monotonic_local_times=ordered_wall_clock,
                          timebase="relative_to_first_offset" if jitter else "explicit_offsets")
    for wall_clock, zone, *row in selected:
        yield timestamp(wall_clock+(baseline if jitter else zone)), *row


class Stream:
    def __init__(self):
        self.devices = {}
        self.contexts = {}
        self.active = {}
        self.packets = []
        self.anomalies = Counter()

    def record(self, row):
        t, n, event, pid, d = row
        if event in TDR or event == 17:
            return
        try:
            if event in (27, 28, 29):
                handle = d["hDevice"]
                if event == 28:
                    self.devices.pop(handle, None)
                else:
                    self.devices[handle] = d["pDxgAdapter"]
                return
            ctx = d["hContext"]
            if event in (30, 31, 32):
                if event == 31:
                    self.contexts[ctx] = (n, {}, True)
                else:
                    mapping = dict(node=d["NodeOrdinal"], engine_affinity=d.get("EngineAffinity"),
                                   adapter=self.devices.get(d["hDevice"]))
                    self.contexts[ctx] = (n, mapping, False)
                return
            life, mapping, destroyed = self.contexts.get(ctx, (0, {}, False))
            if destroyed:
                self.anomalies["no_live_context"] += 1
                return
            dma = event in (175, 176)
            seq = d["ulQueueSubmitSequence" if dma else "SubmitSequence"]
            packet = (d["PacketType"], d["uliSubmissionId" if event == 175 else "uliCompletionId"]) if dma else d["pQueuePacket"]
            key = ("dma" if dma else "queue", ctx, life, seq, packet)
            if event in QUEUE_START or event == 175:
                p = dict(kind=key[0], context=hex(ctx), context_lifetime=life, seq=seq, start=n,
                         start_time=t, pid=pid, adapter=hex(mapping["adapter"]) if mapping.get("adapter") else None,
                         node=mapping.get("node"), engine_affinity=mapping.get("engine_affinity"))
                if dma:
                    p.update(packet_type=packet[0], fence=packet[1], dma_buffer=hex(d["pDmaBuffer"]) if "pDmaBuffer" in d else None)
                else:
                    p.update(queue_packet=hex(packet), submit_event=event,
                             dma_buffer=hex(d["hDmaBuffer"]) if "hDmaBuffer" in d else None,
                             is_present=bool(d["bPresent"]) if "bPresent" in d else None,
                             dma_buffer_size=d.get("DmaBufferSize"))
                self.packets.append(p)
                if key in self.active:
                    self.anomalies["overlapping_identical_keys"] += 1
                    for old in self.active[key]:
                        old.setdefault("overlap_time",t)
                    p["overlap_time"] = t
                self.active.setdefault(key, []).append(p)
                return
            preempt = d["bPreempted"]
            expired = False if dma else d["bTimeouted"]
            if key not in self.active:
                self.anomalies["stop_without_start"] += 1
                return
            items = self.active[key]
            if len(items) > 1:
                # A later stop cannot resolve which overlapping start it completed.
                self.anomalies["ambiguous_stop"] += 1
                return
            p = items[0]
            if preempt and not dma and not expired:
                p.setdefault("queue_preemptions", []).append((n,t))
                return
            p.update(stop=n, stop_time=t, disposition="timed_out" if expired else "preempted" if preempt else "completed")
            del self.active[key]
        except KeyError:
            self.anomalies[f"undecoded_{event}"] += 1


def packet_ref(p):
    if p is None:
        return None
    return {k:v for k,v in p.items() if k not in ("overlap_time", "queue_preemptions")}


def vsync_window(rows, start, cut):
    targets = defaultdict(list)
    adapter = cut[4]["pDxgAdapter"]
    for t,n,e,_,d in rows:
        if e != 17 or d.get("pDxgAdapter") != adapter:
            continue
        fields = ("VidPnSourceId","VidPnTargetId","FrameNumber","FrameQPCTime")
        if all(k in d for k in fields):
            target = targets[d["VidPnSourceId"],d["VidPnTargetId"]]
            if start["start_time"] < t < cut[0]:
                target.append(dict(row=n,frame=d["FrameNumber"],qpc=d["FrameQPCTime"]))
    outputs = []
    for (source,target), samples in sorted(targets.items()):
        differences = [(b["frame"]-a["frame"]) % 2**32 for a,b in zip(samples,samples[1:])]
        gaps = [b["qpc"]-a["qpc"] for a,b in zip(samples,samples[1:])]
        outputs.append(dict(source=source,target=target,records=len(samples),
                            distinct_frames=len({s["frame"] for s in samples}),
                            first=samples[0] if samples else None,last=samples[-1] if samples else None,
                            consecutive_frame_numbers=all(v==1 for v in differences) if differences else None,
                            strictly_advancing_qpc=all(v>0 for v in gaps) if gaps else None,
                            largest_gap_ticks=max(gaps,default=None),smallest_gap_ticks=min(gaps,default=None)))
    return dict(adapter=hex(adapter),after_dma_start=start["start"],before_engine_timeout=cut[1],outputs=outputs)


def analyze_rows(rows, events_lost, engine=None):
    rows = sorted(rows, key=lambda row: row[:2])
    incidents = [r for r in rows if r[2] in TDR]
    incident = next((r for r in incidents if engine is None or
                     (r[2] == 540 and r[4].get("EngineOrdinal") == engine)), None)
    boundary = incident[0] if incident else None
    stream = Stream()
    for row in rows:
        stream.record(row)
    logical = defaultdict(list)
    for p in stream.packets:
        if p["kind"] == "queue":
            logical[p["context"],p["context_lifetime"],p["seq"]].append(p)
    for p in stream.packets:
        if p["kind"] != "dma":
            continue
        scoped = [q for q in logical[p["context"],p["context_lifetime"],p["seq"]]
                  if q["start_time"] < p["start_time"] and
                  ("stop_time" not in q or p["start_time"] < q["stop_time"]) and
                  ("overlap_time" not in q or q["overlap_time"] > p["start_time"])]
        if len(scoped) == 1:
            q, = scoped
            p["queue_submit"] = {k:q[k] for k in ("start","pid","submit_event","queue_packet","is_present",
                                                   "dma_buffer","dma_buffer_size")}
    def before(t):
        return boundary is None or t < boundary
    closed_contexts = defaultdict(list)
    for t, _, eid, _, d in rows:
        if eid in (30,31,32) and "hContext" in d:
            closed_contexts[hex(d["hContext"])].append((t,eid))
    groups = defaultdict(lambda: {"completed": [], "open": []})
    for p in stream.packets:
        if not before(p["start_time"]):
            continue
        if p.get("overlap_time") is not None and before(p["overlap_time"]):
            continue
        g = groups[p["kind"],p["context"],p["context_lifetime"]]
        if "stop_time" in p and before(p["stop_time"]):
            if p["disposition"] == "completed":
                g["completed"].append(p)
        elif (boundary is None or p.get("stop_time") != boundary) and not any(
                p["start_time"] < t and before(t) for t,_ in closed_contexts[p["context"]]):
            g["open"].append(p)
    observed = []
    for (kind,ctx,life),group in sorted(groups.items()):
        done = max(group["completed"], key=lambda p:(p["stop_time"],p["stop"]), default=None)
        open_ = group["open"]
        observed.append(dict(kind=kind, context=ctx, lifetime=life, last_completed=packet_ref(done),
                             first_outstanding=packet_ref(open_[0]) if open_ else None, outstanding_count=len(open_)))
    result = dict(events_lost=events_lost, coverage="trace_has_no_scheduler_submissions" if not stream.packets else
                  "loss_or_loss_unknown" if events_lost != 0 else "observed_segment",
                  boundary="first_observed_tdr" if incident else "end_of_trace_no_observed_tdr",
                  tdr_events=[dict(row=n,time=t,event=e,task=TDR[e],fields=d) for t,n,e,_,d in incidents],
                  rows_tied_with_boundary=[r[1] for r in rows if incident and r[0]==boundary and r[2] in PACKET_IDS],
                  observed_contexts=observed, anomalies=dict(stream.anomalies), submission_count=len(stream.packets))
    if engine is not None:
        result.update(requested_engine=engine, selected_event_row=incident[1] if incident else None,
                      boundary="first_matching_engine_timeout" if incident else "no_matching_engine_timeout")
    if incident and incident[2]==540:
        d = incident[4]
        required = ("pDxgAdapter","NodeOrdinal","EngineOrdinal","LastHwCompletedFenceId","LastHwSubmittedFenceId")
        if all(k in d for k in required):
            completed,submitted = d["LastHwCompletedFenceId"],d["LastHwSubmittedFenceId"]
            pending, last = [],[]
            for group in groups.values():
                for disposition, packets in group.items():
                    for p in packets:
                        if p["kind"] != "dma" or (p["adapter"] and p["adapter"] != hex(d["pDxgAdapter"])):
                            continue
                        if p["node"] is not None and p["node"] != d["NodeOrdinal"]:
                            continue
                        if disposition == "completed" and p["fence"] == completed:
                            last.append(p)
                        elif disposition == "open" and completed < p["fence"] <= submitted:
                            pending.append(p)
            result["engine_timeout"] = dict(adapter=hex(d["pDxgAdapter"]),node=d["NodeOrdinal"],engine=d["EngineOrdinal"],
                hw_last_completed=completed,hw_last_submitted=submitted,
                fence_order="wrap_or_reset_unresolved" if submitted<completed else "monotonic_interval",
                last_completed_matches=[packet_ref(p) for p in last],
                outstanding_fence_matches=[packet_ref(p) for p in sorted(pending,key=lambda p:(p["start_time"],p["start"]))],
                attribution="candidate_fence_matches_only_dma_events_lack_engine_ordinal")
            if pending:
                start = min(pending,key=lambda p:(p["start_time"],p["start"]))
                result["vsync_during_timeout_window"] = vsync_window(rows,start,incident)
    return result


def analyze(path, engine=None):
    with tempfile.TemporaryDirectory(prefix="elish-r14-") as temp:
        xml, summary = (Path(temp)/n for n in ("events.xml","summary.txt"))
        subprocess.run(["tracerpt.exe",str(path.resolve()),"-of","XML","-o",str(xml),"-summary",str(summary),"-y"],
                       cwd=temp,check=True,stdout=subprocess.DEVNULL)
        raw = summary.read_bytes()
        text = raw.decode("utf-16" if raw[:2] in (b"\xff\xfe",b"\xfe\xff") else "ascii",errors="replace")
        lost = re.search(r"Total\s+Events\s+Lost\s+(\d+)",text,re.I)
        clock_info = {}
        result = analyze_rows(read_events(xml,clock_info=clock_info),int(lost[1]) if lost else None,engine)
        result["trace_clock"] = clock_info
    with path.open("rb") as f:
        result["etl_sha256"] = hashlib.file_digest(f,"sha256").hexdigest()
    return result


if __name__=="__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("etl", type=Path)
    cli.add_argument("--out", type=Path, required=True)
    cli.add_argument("--engine", type=int)
    args=cli.parse_args()
    args.out.write_text(json.dumps(analyze(args.etl,args.engine),indent=2)+"\n",encoding="utf-8")
