"""Verify the three controls from their original ETL files."""
import json
from pathlib import Path
import re
from queue_report import analyze

HERE = Path(__file__).resolve().parent
ARCHIVES = {
    "r11": "hfi1r11/live/result/frame.etl",
    "r12": "hfi1r12/live/result/frame.etl",
    "r13": "hfi1r13/live-01/kd/system-tail.etl",
}


def check_vsync(trace, report):
    probe = trace.with_name("oneframe.log").read_text(encoding="utf-8-sig")
    hz = int(re.search(r"qpc_frequency=([\da-fA-F]+)", probe)[1], 16)
    window = report["vsync_during_timeout_window"]
    output, = window["outputs"]
    assert (output["source"],output["target"],output["distinct_frames"]) == (0,0,3606)
    assert output["consecutive_frame_numbers"] and output["strictly_advancing_qpc"]
    assert (output["first"]["frame"],output["last"]["frame"],output["largest_gap_ticks"]) == (17763,21368,167123)
    return dict(**window,qpc_frequency=hz,largest_gap_ms=output["largest_gap_ticks"]*1000/hz)


def verify():
    out = {}
    for run, relative in ARCHIVES.items():
        report = analyze(HERE.parent / relative)
        out[run] = {k:report[k] for k in ("etl_sha256","submission_count","events_lost","coverage","boundary","anomalies","trace_clock")}
        assert report["events_lost"] == 0
        if run == "r13":
            assert report["submission_count"] == 0 and not report["tdr_events"]
        elif run == "r11":
            assert not report["tdr_events"] and report["submission_count"] > 0
            # Independent archive control: last completed queue packet on probe context.
            rows = [g for g in report["observed_contexts"] if g["kind"]=="queue"
                    and g["context"]=="0xffff8b832c5afde0" and g["last_completed"]]
            group, = rows
            assert (group["last_completed"]["seq"],group["last_completed"]["stop"]) == (5,5092)
            out[run]["probe_context_last_completed"] = group["last_completed"]
        else:
            engine = report["engine_timeout"]
            assert report["tdr_events"][0]["row"] == 103073
            assert (engine["hw_last_completed"],engine["hw_last_submitted"]) == (0x851,0x853)
            last, = engine["last_completed_matches"]
            assert (last["seq"],last["stop"]) == (527,70108)
            assert [(r["seq"],r["fence"],r["disposition"],r["stop"]) for r in engine["outstanding_fence_matches"]] == [
                (4665,0x852,"completed",103211),(4668,0x853,"preempted",103216)]
            assert [r["queue_submit"]["pid"] for r in engine["outstanding_fence_matches"]] == [1512,1512]
            assert [r["queue_submit"]["dma_buffer_size"] for r in engine["outstanding_fence_matches"]] == [6128,3208]
            out[run].update(first_tdr=report["tdr_events"][0],engine_timeout=engine,
                            vsync_during_timeout_window=check_vsync(HERE.parent/relative,report))
    return out


if __name__ == "__main__":
    (HERE/"queue-verification.json").write_text(json.dumps(verify(),indent=2)+"\n",encoding="utf-8")
