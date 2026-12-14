import json
from pathlib import Path

OUT_DIR = Path(r"c:\elish-pc\work\tasks\gpu-swarm-20261204\etl-forensics")

for tag in ["desktop_dec4", "nfsu_full_dec4", "nfsu_borderless_dec4", "explorer_focus_nov25", "explorer_ab_driven_nov25"]:
    d = json.loads((OUT_DIR / f"analysis_{tag}.json").read_text())
    for t in d["timelines"]:
        print(f"\n=== {tag} HANG #{t['hang_index']} ({t['comp_fence']}->{t['sub_fence']}) ===")
        print(f"540={t['at_540']} -> 547={t['at_547']} ({t['ms_540_to_547']}ms) -> 548={t['at_548']} ({t['ms_547_to_548']}ms) -> 177={t['at_177_max']} ({t['ms_548_to_177']}ms) [total={t['ms_540_to_177']}ms]")
        print("--- window_submit (dt_ms in [-50, +25] or non-181/power/467/540/177) ---")
        for e in t["window_submit"]:
            if -50 <= e["dt_ms"] <= 25 or e["ev"] in ("DXG_540", "DXG_547", "DXG_548", "DXG_177", "DXG_467", "DXG_30", "DXG_31", "DXG_27", "DXG_28", "DXG_203", "DXG_209", "DXG_222", "DXG_257", "DXG_360", "DXG_428", "DXG_429"):
                print(f"  {e['dt_ms']:9.3f}ms {e['at']} {e['ev']:12s} {e['d']}")
        print(f"--- window_recovery (count={len(t['window_recovery'])}) ---")
        for e in t["window_recovery"][:80]:
            print(f"  {e['dt_ms']:9.3f}ms {e['at']} {e['ev']:12s} {e['d']}")
        if len(t["window_recovery"]) > 80:
            print(f"  ... ({len(t['window_recovery']) - 80} more events)")
