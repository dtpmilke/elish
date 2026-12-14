import json
from pathlib import Path

OUT_DIR = Path(r"c:\elish-pc\work\tasks\gpu-swarm-20261204\etl-forensics")

for f in sorted(OUT_DIR.glob("analysis_*.json")):
    d = json.loads(f.read_text())
    print(f"\n================ {d['tag']} ({d['file']}) ================")
    print("  nodes:", d["nodes"], "paging_node:", d["paging_node"])
    print(f"  n0_175={d['node0_total_175']} other_175={d['other_nodes_total_175']} sw_total={d['node0_switch_total']} sw_ok={d['node0_switch_succeeded']} sw_hung={d['node0_switch_hung']} same_hung={d['node0_same_ctx_hung']}")
    print("  ok_switch_stats:", json.dumps(d["ok_switch_stats"]))
    if d["hung_switch_records"] or d["hung_same_ctx_records"]:
        for r in d["hung_switch_records"] + d["hung_same_ctx_records"]:
            print(f"  [FLAGGED] fence={r['fence']} seq={r['seq']} is_sw={r['is_switch']} first={r['first_on_ctx']} ctx_idx={r['ctx_submit_idx']} proc={r['proc']}({r['pid']}) hctx={r['hctx']} prev={r['prev_hctx']} idle_us={r['idle_gap_us']} since_prev_us={r['since_prev_us']} dur_us={r['dur_to_comp_us']} p22={r['p22_results']} pg={r['paging_50ms']} ot175={r['other_node_175_50ms']} alloc={r['alloc_50ms']} fstate={r['fstate']} qstats={r['qstats_177']}")
    for t in d["timelines"]:
        print(f"  --- HANG #{t['hang_index']} fences {t['comp_fence']}->{t['sub_fence']} ---")
        print(f"    stuck_175={t['first_stuck_175_at']} -> 540={t['at_540']} ({t['ms_stuck_to_540']}ms)")
        print(f"    540->547={t['ms_540_to_547']}ms, 547->548={t['ms_547_to_548']}ms, 548->177={t['ms_548_to_177']}ms, TOTAL 540->177={t['ms_540_to_177']}ms")
        print(f"    prev_before_stuck={t['prev_submit_before_stuck']}")
        print(f"    vsync_stuck_540={t['vsync_181_stuck_to_540']} vsync_540_177={t['vsync_181_540_to_177']} gpu_isrs={t['gpu_isrs_total_around_hang']}")
