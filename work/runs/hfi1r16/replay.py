"""Correlate Windows DxgKrnl interrupt information to the first engine-0 TDR."""
import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path
import re
import subprocess
import sys
from tempfile import TemporaryDirectory

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "hfi1r14"))
from queue_report import CONTEXT_IDS, PACKET_IDS, TDR, analyze_rows, read_events

SOURCE = HERE.parent / "hfi1r15"
ARCHIVES = {
    "live-01/disk-237b1f0f": ("be4dd72a4761d0574e5026aebad33e28aca49aa0603c189e90c9dbf838ddece5",
                             (4182, 4183, 4184)),
    "live-02/disk-80fb3d0c": ("0f87009f8f6562e8e2a869879f7f65d231606176beea513d56214cf156764b2a",
                             (18, 19, 20)),
}
QUEUE_IDS = PACKET_IDS | CONTEXT_IDS | TDR.keys() | {17}
EXTRA_IDS = {22: "AttemptPreemption", 177: "DmaPacket/Info", 181: "VSyncInterrupt",
             273: "VSyncDPCMultiPlane", 458: "DdiControlInterrupt2"}
RECOVERY = {216:"BlockGpuAccess",467:"VidSchMarkDeviceAsError",547:"TdrCaptureDumpStart",
            548:"TdrCaptureDumpFinish",553:"VidSchiSyncObjectSetToAlwaysSignaled"}
TYPES = {1: "DMA_COMPLETED", 2: "DMA_PREEMPTED", 4: "DMA_FAULTED"}


def join_qpc(etl, result):
    reader = HERE / "tdr-clock-x64.exe"
    output = subprocess.check_output([reader, etl.resolve()], text=True)
    rows = [tuple(map(int, line.split())) for line in output.splitlines()]
    _, clock, frequency = rows[0]
    result["raw_clock"] = dict(reserved_flags=clock, frequency_hz=frequency)
    engine = result.get("engine_timeout")
    if clock != 1 or frequency <= 0 or not engine:
        return
    first = min((r for r in rows if r[0]==540 and r[4]==0),key=lambda r:r[1],default=None)
    expected = (int(engine["adapter"],16),engine["node"],engine["engine"],
                engine["windows_last_completed"],engine["windows_last_submitted"])
    if not first or first[2:7] != expected:
        raise ValueError("Raw and manifest decoders selected different first engine-0 timeouts")
    engine.update(qpc=first[1], qpc_frequency=frequency, execution_tid=first[7], execution_cpu=first[8])
    for packet in result["dma_packets"]:
        key = (int(packet["context"],16),packet["queue_submit_sequence"],packet["packet_type"],packet["completion_id"])
        for info in packet["windows_dma_interrupt_info"]:
            matches = [r for r in rows if r[0]==177 and r[2:7]==key+(info["interrupt_type"],)
                       and abs((r[1]-first[1])*1000/frequency-info["time_minus_tdr_ms"]) <= 0.0002]
            if len(matches)==1:
                info.update(qpc=matches[0][1],execution_tid=matches[0][7],execution_cpu=matches[0][8])
            else:
                info["qpc"] = None
            info["qpc_candidate_count"] = len(matches)


def match_info(rows, packet, cut):
    key = (int(packet["context"], 16), packet["seq"], packet["packet_type"], packet["fence"])
    matched = []
    for stamp, row, event, pid, data in rows:
        if row <= packet["start"]:
            continue
        if row > packet.get("stop", float("inf")):
            break
        if data.get("hContext") != key[0]:
            continue
        if event in (30, 31, 32):
            break
        if event == 175 and (data.get("ulQueueSubmitSequence"),data.get("PacketType"),data.get("uliSubmissionId")) == key[1:]:
            break
        if event != 177:
            continue
        if tuple(data.get(k) for k in ("hContext","ulQueueSubmitSequence","PacketType","uliCompletionId")) != key:
            continue
        typ = data.get("InterruptType")
        matched.append(dict(row=row, time_minus_tdr_ms=(stamp-cut)/1e6,
                            interrupt_type=typ, meaning=TYPES.get(typ, "other_or_unknown"),
                            execution_pid=pid))
    return dict(context=packet["context"], context_lifetime=packet["context_lifetime"],
                queue_submit_sequence=packet["seq"], packet_type=packet["packet_type"],
                completion_id=packet["fence"], start_row=packet["start"],
                stop_row=packet.get("stop"), disposition=packet.get("disposition"),
                windows_dma_interrupt_info=matched)


def summarize(xml, summary):
    raw = summary.read_bytes()
    text = raw.decode("utf-16" if raw.startswith((b"\xff\xfe",b"\xfe\xff")) else "ascii", errors="replace")
    lost = re.search(r"Total\s+Events\s+Lost\s+(\d+)", text, re.I)
    clocks = {}
    rows = sorted(read_events(xml, QUEUE_IDS | EXTRA_IDS.keys() | RECOVERY.keys(), clocks))
    queue = analyze_rows([r for r in rows if r[2] in QUEUE_IDS], int(lost[1]) if lost else None, 0)
    counts = Counter(r[2] for r in rows)
    result = dict(events_lost=queue["events_lost"], boundary=queue["boundary"], trace_clock=clocks,
                  dxgkrnl_event_counts={f"{event}_{name}":counts[event] for event,name in EXTRA_IDS.items()},
                  raw_hardware_fence=None, raw_gpu_irq_status=None, miniport_callback_entry=None,
                  callback_notification_payload=None,
                  direct_evidence="DxgKrnl-only analysis; physical register value, GPU IRQ assertion and QCDX callsite require separate instrumentation.")
    cutoff = next((r for r in rows if r[2] == 540 and r[4].get("EngineOrdinal") == 0), None)
    if not cutoff:
        return result
    stamp, ordinal, _, _, fields = cutoff
    engine = queue.get("engine_timeout")
    if engine is None:
        result.update(undecoded_timeout_row=ordinal, decoded_timeout_fields=fields)
        return result
    result["engine_timeout"] = dict(row=ordinal, adapter=engine["adapter"], node=engine["node"],
                                    engine=engine["engine"], windows_last_completed=fields["LastHwCompletedFenceId"],
                                    windows_last_submitted=fields["LastHwSubmittedFenceId"])
    info = sorted((r for r in rows if r[2] in (30,31,32,175,177)),key=lambda r:r[1])
    packets = engine["last_completed_matches"] + engine["outstanding_fence_matches"]
    result["dma_packets"] = [match_info(info, p, stamp) for p in packets]
    late = [item["row"] for p in result["dma_packets"] for item in p["windows_dma_interrupt_info"]
            if item["row"] > ordinal]
    if late:
        first_late = min(late)
        intermediate = [r for r in rows if ordinal < r[1] < first_late and r[2] in RECOVERY]
        result["interleaved_recovery_events"] = [
            dict(event=e,name=RECOVERY[e],count=len(group),first_row=group[0],last_row=group[-1])
            for e in RECOVERY if (group := [r[1] for r in intermediate if r[2]==e])]
    result["matching_scope"] = engine["attribution"]
    result["vsync_during_timeout_window"] = queue.get("vsync_during_timeout_window")
    return result


def analyze(etl, expected_digest=None):
    with etl.open("rb") as f:
        digest = hashlib.file_digest(f, "sha256").hexdigest()
    if expected_digest and digest != expected_digest:
        raise ValueError(f"Archive fingerprint mismatch: {etl}")
    with TemporaryDirectory(prefix="elish-r16-") as temp:
        xml, summary = (Path(temp)/name for name in ("events.xml","summary.txt"))
        subprocess.run(["tracerpt.exe",str(etl.resolve()),"-of","XML","-o",str(xml),"-summary",str(summary),"-y"],
                       check=True, stdout=subprocess.DEVNULL,cwd=temp)
        result = summarize(xml, summary)
    join_qpc(etl, result)
    result.update(etl_sha256=digest, etl_bytes=etl.stat().st_size)
    return result


def verify_r15():
    results = {}
    for run,(digest,expected) in ARCHIVES.items():
        result = analyze(SOURCE/run/"result/frame.etl.001", digest)
        packets = result["dma_packets"]
        if result["events_lost"] != 0 or tuple(p["completion_id"] for p in packets) != expected:
            raise ValueError(f"{run}: unexpected timeout boundary or ETW loss")
        expected_info = [(1,True),(1,False),(2,False)]
        for pkt, expected_pair in zip(packets,expected_info):
            infos = pkt["windows_dma_interrupt_info"]
            if len(infos) != 1 or infos[0].get("qpc") is None or (infos[0]["interrupt_type"], infos[0]["time_minus_tdr_ms"] < 0) != expected_pair:
                raise ValueError(f"{run}: unexpected DmaPacket/Info for {pkt['completion_id']}")
        results[run] = result
    return results


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--r15", action="store_true", help="Replay both pinned r15 disk traces")
    mode.add_argument("--etl", type=Path, help="Analyze one boot ETL, including a future r16 recording")
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    report = verify_r15() if args.r15 else analyze(args.etl)
    args.out.write_text(json.dumps(report, indent=2)+"\n",encoding="utf-8")
