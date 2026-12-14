import json
import sys
from pathlib import Path

root = Path(__file__).resolve().parent
sys.path.insert(0, str(root.parent / "etl-forensics"))
from verify_recovery import fmt, load_events


for phase in sys.argv[1:]:
    events, isr, lost = load_events(root / f"{phase}.etl")
    if not events[175] or not events[177]:
        raise SystemExit(f"{phase}: expected an active DxgKrnl trace")
    result = {"phase": phase, "lost": lost, "submit": len(events[175]), "notify": len(events[177]),
              "kernel_isr": len(isr), "timeouts": []}
    for stamp, pid, tid, adapter, node, engine, done, sent in events[540]:
        result["timeouts"].append({"at": fmt(stamp), "pid": pid, "tid": tid, "adapter": hex(adapter),
                                   "node": node, "engine": engine, "completed": done, "submitted": sent})
    print(json.dumps(result))
