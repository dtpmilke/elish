"""Verify the original r10 receipts, DSI observations and TDR stack offline."""
import argparse
from collections import Counter
from datetime import datetime
import json
from pathlib import Path
import re


DEFAULT_LIVE = Path(__file__).resolve().parents[1] / "hfi1r10" / "live"


def require(condition, message):
    if not condition:
        raise ValueError(message)


def read_json(path):
    return json.loads(path.read_text(encoding="utf-8-sig"))


def replay(live=DEFAULT_LIVE):
    live = Path(live)
    capture = live / "capture"
    session = read_json(capture / "session.json")
    fatal = read_json(live / "fatal-state.json")
    identity = [fatal[k] for k in ("BootId", "WrapperPid", "WrapperStartTicks", "KdPid")]
    require(identity == session["session"] and fatal["FatalCollected"], "session identity or fatal collection mismatch")
    base = session["base"]
    owner = session["owner"]

    def receipt(number):
        rec = read_json(capture / f"{number:03}.json")
        require(rec["BootId"] == identity[0] and rec["Consumed"] and not rec["Errors"],
                f"bad receipt {number}")
        if rec["ExitCode"] == 3:
            require(rec["State"] == "dispatched_not_completed", f"invalid resume {number}")
        else:
            require(rec["ExitCode"] == 0 and rec["Ack"] == f"__KD_ACK_{rec['RequestId']}_END__",
                    f"invalid ACK {number}")
        return rec

    require(session["entry_armed"] and f"pc={base + 0x1335f0:x}" in receipt(1)["Output"], "missing entry")
    gate = receipt(6)["Output"].replace("`", "")
    require(f"{base + 0xf40fc:x}" in gate and f"R10-GATE-{owner}" in gate, "missing gate")
    require(receipt(7)["ExitCode"] == 3 and f"R10VAL {base + 0xf40fc:x}" in receipt(8)["Output"],
            "missing stop before paired stores")
    listing = receipt(34)["Output"]
    require("R10-PAIR_BEGIN " in listing and "R10-PAIR_DONE " in listing and owner in listing,
            "missing launch probe listing")
    require(receipt(35)["ExitCode"] == 3 and re.fullmatch(r"\d+: kd>", receipt(57)["Output"].strip()),
            "capture or cleanup receipt mismatch")
    resumed = receipt(58)
    require(resumed["ExitCode"] == 3 and datetime.fromisoformat(resumed["CompletedUtc"]) <
            datetime.fromisoformat(fatal["LastEventUtc"]), "unexpected trace/fault ordering")

    events = []
    for line in (capture / "trace.log").read_text(encoding="utf-8-sig").splitlines():
        match = re.fullmatch(r"(?:\d+: kd> )?R10-([A-Z_]+) (.+)", line.strip())
        if match:
            fields = dict(part.split("=", 1) for part in match[2].split())
            require(fields.pop("owner") == owner, "trace owner mismatch")
            events.append((match[1], {k: int(v, 16) for k, v in fields.items()}))
    counts = Counter(name for name, _ in events)
    observed = {"TARGET", "PAIR_BEGIN", "PAIR_DONE", "WAIT_RETURN", "PORT_EXIT", "SET", "SETRET", "ISR", "MDSS"}
    require(set(counts) == observed, "unexpected marker inventory in r10 archive")
    target = events[0][1]
    require(events[0][0] == "TARGET" and counts["TARGET"] == 1, "missing target")
    starts = [i for i, (name, _) in enumerate(events) if name == "PAIR_BEGIN"]
    require(len(starts) == counts["PAIR_DONE"] == 2, "expected two paired launches")
    for start, end in zip(starts, starts[1:] + [len(events)]):
        packet = events[start:end]
        pair = packet[0][1]
        require(packet[1] == ("PAIR_DONE", pair) and pair["mask"] == 3 and pair["value"] == 1
                and pair["dsi0"] != pair["dsi1"], "incomplete paired launch")
        require(all(pair[key] == target[key] for key in ("h0", "h1", "thread", "sp")), "unexpected DSI target")
        waits = [w for name, w in packet if name == "WAIT_RETURN"]
        require([w["handle"] for w in waits] == [target["h0"], target["h1"]] and
                all(w["left"] == 2 and w["result"] == 0 and all(w[k] == pair[k] for k in ("job", "thread", "sp"))
                    for w in waits), "DSI wait mismatch")

    fatal_text = (live / fatal["FatalFile"]).read_text(encoding="utf-8-sig")
    require("VIDEO_TDR_FAILURE (116)" in fatal_text and "0x116_IMAGE_qcdxkm8250.sys" in fatal_text,
            "TDR signature mismatch")
    frames = re.findall(r"(?m)^[\da-f]{2} [\da-f`]+ [\da-f`]+\s+(\w+!\w+)\+", fatal_text)
    chain = ["dxgkrnl!TdrBugcheckOnTimeout", "dxgkrnl!TdrIsRecoveryRequired", "dxgmms2!VidSchiReportHwHang",
             "dxgmms2!VidSchWaitForCompletionEvent", "dxgmms2!VidSchiWaitForDrainFlipQueue"]
    require(any(frames[i:i + len(chain)] == chain for i in range(len(frames))), "missing contiguous TDR stack")
    return {"boot": identity[0], "dsi_launches": len(starts), "dsi_wait_returns": counts["WAIT_RETURN"],
            "target_event_sets": sum(name == "SET" and e["obj"] == target["obj"] for name, e in events),
            "capture_ended_before_fault": True, "bugcheck": "0x116", "fault_stack": chain,
            "frame_chain": "unobserved", "unavailable_in_r10": ["submit fence ID", "completed fence ID",
                                                                  "flip request ID", "matching flip acknowledgement"]}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("live", type=Path, nargs="?", default=DEFAULT_LIVE)
    print(json.dumps(replay(parser.parse_args().live), indent=2))
