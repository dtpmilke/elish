import ctypes as c
import json
from collections import Counter, defaultdict
from datetime import datetime, timedelta, timezone
from pathlib import Path
from struct import unpack_from
from uuid import UUID

EPOCH = datetime(1601, 1, 1, tzinfo=timezone.utc)
TZ = timezone(timedelta(hours=4))
def fmt(t): return (EPOCH + timedelta(microseconds=t // 10)).astimezone(TZ).isoformat()

class EventHeader(c.Structure):
    _fields_ = [
        ("Size", c.c_uint16), ("HeaderType", c.c_uint16),
        ("Flags", c.c_uint16), ("EventProperty", c.c_uint16),
        ("ThreadId", c.c_uint32), ("ProcessId", c.c_uint32),
        ("TimeStamp", c.c_int64), ("ProviderId", c.c_ubyte * 16),
        ("EventId", c.c_uint16), ("DescriptorRemainder", c.c_ubyte * 14),
        ("ProcessorTime", c.c_uint64), ("ActivityId", c.c_ubyte * 16),
    ]

class EventRecord(c.Structure):
    _fields_ = [
        ("header", EventHeader), ("buffer_context", c.c_uint32),
        ("extended_count", c.c_uint16), ("data_size", c.c_uint16),
        ("extended_data", c.c_void_p), ("data", c.c_void_p), ("context", c.c_void_p),
    ]

RecordCallback = c.WINFUNCTYPE(None, c.POINTER(EventRecord))

class TraceLogfile(c.Structure):
    _fields_ = [
        ("LogFileName", c.c_wchar_p), ("LoggerName", c.c_wchar_p),
        ("CurrentTime", c.c_int64), ("BuffersRead", c.c_uint32),
        ("ProcessTraceMode", c.c_uint32),
        ("CurrentEvent", c.c_uint64 * 11), ("LogfileHeader", c.c_uint64 * 35),
        ("BufferCallback", c.c_void_p), ("BufferSize", c.c_uint32),
        ("Filled", c.c_uint32), ("EventsLost", c.c_uint32),
        ("EventRecordCallback", RecordCallback), ("IsKernelTrace", c.c_uint32),
        ("Context", c.c_void_p),
    ]

advapi = c.WinDLL("advapi32", use_last_error=True)
advapi.OpenTraceW.argtypes = [c.POINTER(TraceLogfile)]
advapi.OpenTraceW.restype = c.c_uint64
advapi.ProcessTrace.argtypes = [c.POINTER(c.c_uint64), c.c_uint32, c.c_void_p, c.c_void_p]
advapi.ProcessTrace.restype = c.c_uint32
advapi.CloseTrace.argtypes = [c.c_uint64]
advapi.CloseTrace.restype = c.c_uint32

DXG = UUID("802ec45a-1e99-4b83-9920-87c98277ba9d").bytes_le
DXGI = UUID("ca11c036-0102-4a2d-a6ad-f03cfed5d3c9").bytes_le
PROC = UUID("3d6fa8d0-fe05-11d0-9dda-00c04fd7ba7c").bytes_le
OUT_DIR = Path(r"c:\elish-pc\work\tasks\gpu-swarm-20261204\etl-forensics")

ETLS = [
    ("desktop_dec4", r"c:\elish-pc\work\tasks\gpu-nfsu-plan-20261125\elish-REDACTED-185547.etl", None),
    ("desktop_manual_dec4", r"c:\elish-pc\work\tasks\gpu-nfsu-plan-20261125\elish-REDACTED-20261204.etl", None),
    ("nfsu_full_dec4", r"c:\elish-pc\work\tasks\gpu-nfsu-plan-20261125\elish-nfsu-gpu-20261204.etl", 10248),
    ("nfsu_borderless_dec4", r"c:\elish-pc\work\tasks\gpu-nfsu-plan-20261125\elish-nfsu-borderless-gpu-20261204.etl", 6136),
    ("explorer_focus_nov25", r"c:\elish-pc\work\tasks\explorer-lag-20261125\elish-explorer-focus-20261125.etl", None),
    ("explorer_ab_driven_nov25", r"c:\elish-pc\work\tasks\explorer-lag-20261125\elish-explorer-animation-ab-driven-20261125.etl", None),
    ("explorer_ab_clean_nov25", r"c:\elish-pc\work\tasks\explorer-lag-20261125\elish-explorer-animation-ab-20261125.etl", None),
]

def parse_proc_name(pl):
    if len(pl) < 36:
        return None
    pid = unpack_from("<I", pl, 8)[0]
    idx = pl.find(b".exe\x00")
    if idx != -1:
        s = idx
        while s > 0 and 32 <= pl[s-1] < 127:
            s -= 1
        return pid, pl[s:idx+4].decode("ascii", errors="replace")
    return pid, None

def run_one(tag, p_str, target_pid):
    proc_names = {0: "Idle", 4: "System"}
    dxg_procs = {}       # DxgProcess -> pid
    pid_to_dxgproc = {}  # pid -> DxgProcess
    devices = {}
    contexts = {}
    ctx_pid_from_178 = {}
    submits_175 = []
    comps_176 = []
    notifs_177 = []
    queues_178 = {}      # (hctx, seq) -> dict
    qstop_180 = []
    preempt_22 = []
    tdr_540 = []
    tdr_547 = []
    tdr_548 = []
    err_467 = []
    power_events = []
    paging_events = []   # (ts, eid, hproc, detail)
    alloc_events = []    # (ts, eid, hproc, hdev, sz)
    dev_evts = []
    ctx_evts = []
    proc_evts = []
    getdevstate_182 = []
    dxgi_evts = []
    first_ts = None
    last_ts = None

    @RecordCallback
    def cb(rec_ptr):
        nonlocal first_ts, last_ts
        rec = rec_ptr.contents
        h = rec.header
        ts = h.TimeStamp
        if first_ts is None or ts < first_ts:
            first_ts = ts
        if last_ts is None or ts > last_ts:
            last_ts = ts
        prov = bytes(h.ProviderId)
        pid = h.ProcessId
        tid = h.ThreadId
        eid = h.EventId

        if prov == PROC:
            if (h.Flags & 0x40) and rec.data and rec.data_size >= 36:
                res = parse_proc_name(c.string_at(rec.data, rec.data_size))
                if res and res[1]:
                    proc_names[res[0]] = res[1]
            return
        if prov == DXGI:
            if target_pid is not None and pid == target_pid:
                dxgi_evts.append((ts, eid, tid))
            return
        if prov != DXG or not (h.Flags & 0x40) or not rec.data:
            return
        pl = c.string_at(rec.data, rec.data_size)

        if eid == 175 and len(pl) >= 40:
            hctx, hqctx, ptype, sub_id, qseq, pdma, qstat = unpack_from("<QQIQIQI", pl)
            submits_175.append((ts, pid, tid, hctx, hqctx, ptype, sub_id, qseq, pdma, qstat))
        elif eid == 176 and len(pl) >= 28:
            hctx, ptype, cid, qseq, pre = unpack_from("<QIQII", pl)
            comps_176.append((ts, hctx, ptype, cid, qseq, pre))
        elif eid == 177 and len(pl) >= 48:
            hctx, ptype, cid, qseq, it, qs, va, pff, fp = unpack_from("<QIQIIIQIQ", pl)
            notifs_177.append((ts, pid, tid, hctx, ptype, cid, qseq, it, qs, va, pff))
        elif eid == 178 and len(pl) >= 40:
            hctx, ptype, qseq, dsz, alen, plen, pres, hdma, pqp = unpack_from("<QIIQIIIQQ", pl)
            ctx_pid_from_178[hctx] = pid
            queues_178[(hctx, qseq)] = {"ts": ts, "pid": pid, "tid": tid, "ptype": ptype, "dsz": dsz, "allocs": alen, "patches": plen, "pres": pres}
        elif eid == 180 and len(pl) >= 32:
            hctx, ptype, qseq, pre, tout, pqp = unpack_from("<QIIIIQ", pl)
            qstop_180.append((ts, pid, tid, hctx, ptype, qseq, pre, tout))
        elif eid == 22 and len(pl) >= 12:
            hctx, res = unpack_from("<QI", pl)
            preempt_22.append((ts, hctx, res))
        elif eid == 540 and len(pl) >= 36:
            adp, node, eng, comp, sub, psusp, rint = unpack_from("<QIIQQII", pl)
            tdr_540.append((ts, adp, node, eng, comp, sub))
        elif eid == 547 and len(pl) >= 12:
            tdr_547.append((ts, unpack_from("<QI", pl)[1]))
        elif eid == 548 and len(pl) >= 16:
            adp, fl, st = unpack_from("<QII", pl)
            tdr_548.append((ts, fl, st))
        elif eid == 467 and len(pl) >= 16:
            dev, fum, rsn = unpack_from("<QII", pl)
            err_467.append((ts, pid, tid, dev, fum, rsn))
        elif eid == 182 and len(pl) >= 12:
            dev, st = unpack_from("<QI", pl)
            getdevstate_182.append((ts, pid, tid, dev, st))
        elif eid in (30, 31, 32) and len(pl) >= 64:
            hdev, node, eng_aff, dmasz, segset, privsz, allocsz, patchsz, flags, hctx, ctxh, parent = unpack_from("<QIIIIIIIIQQQ", pl)
            ctx_evts.append((ts, eid, pid, tid, hdev, node, flags, hctx))
            if eid in (30, 32):
                contexts[hctx] = {"hDevice": hdev, "NodeOrdinal": node, "Flags": flags, "created_ts": ts, "created_eid": eid, "pid": pid, "destroyed_ts": None}
            elif eid == 31 and hctx in contexts:
                contexts[hctx]["destroyed_ts"] = ts
        elif eid in (27, 28, 29) and len(pl) >= 60:
            hproc_id, adp, ctype, hdev, req_vs, dis_to, hthunk, dxgproc, hostdev, vgpu = unpack_from("<QQIQIIIQIQ", pl)
            dev_evts.append((ts, eid, pid, tid, hproc_id, ctype, hdev, dis_to, dxgproc))
            if eid in (27, 29):
                devices[hdev] = {"hProcessId": hproc_id, "ClientType": ctype, "DisableGpuTimeout": dis_to, "DxgProcess": dxgproc, "created_ts": ts, "etl_pid": pid, "destroyed_ts": None}
            elif eid == 28 and hdev in devices:
                devices[hdev]["destroyed_ts"] = ts
        elif eid in (471, 473, 491) and len(pl) >= 24:
            dxgproc, proc_id, host_h, pflags = unpack_from("<QQII", pl)
            proc_evts.append((ts, eid, pid, tid, dxgproc, proc_id, pflags))
            if eid in (471, 491):
                dxg_procs[dxgproc] = proc_id
                pid_to_dxgproc[proc_id] = dxgproc
        elif eid in (203, 209, 257) and len(pl) >= 16:
            adp, ci, st = unpack_from("<QII", pl)
            power_events.append((ts, eid, ci, st))
        elif eid == 309 and len(pl) >= 104:
            hproc, umode, first_va = unpack_from("<QIQ", pl, 84)
            paging_events.append((ts, 309, hproc, first_va))
        elif eid == 310 and len(pl) >= 60:
            adp, hdma, cont, halloc, seg, soff, hproc, sva, eva = unpack_from("<QQIQIQQQQ", pl)
            paging_events.append((ts, 310, hproc, sva))
        elif eid in (322, 323) and len(pl) >= 40:
            obj, pq, pqp, seqid, op = unpack_from("<QQQQI", pl)
            paging_events.append((ts, eid, obj, op))
        elif eid == 33 and len(pl) >= 32:
            hproc, hdev, adp, fl, asz = unpack_from("<QQQIQ", pl)
            alloc_events.append((ts, 33, hproc, hdev, asz))
        elif eid == 36 and len(pl) >= 32:
            hproc, hdev, adp, vm_a = unpack_from("<QQQQ", pl)
            alloc_events.append((ts, 36, hproc, hdev, vm_a))

    lf = TraceLogfile()
    lf.LogFileName = str(Path(p_str).resolve())
    lf.ProcessTraceMode = 0x10000000
    lf.EventRecordCallback = cb
    handle = advapi.OpenTraceW(c.byref(lf))
    advapi.ProcessTrace(c.byref(c.c_uint64(handle)), 1, None, None)
    advapi.CloseTrace(handle)

    submits_175.sort(key=lambda x: x[0])
    comps_176.sort(key=lambda x: x[0])
    notifs_177.sort(key=lambda x: x[0])
    preempt_22.sort(key=lambda x: x[0])
    power_events.sort(key=lambda x: x[0])
    paging_events.sort(key=lambda x: x[0])
    alloc_events.sort(key=lambda x: x[0])
    tdr_540.sort(key=lambda x: x[0])

    def ctx_info(hctx):
        cinfo = contexts.get(hctx)
        if cinfo:
            dinfo = devices.get(cinfo["hDevice"], {})
            rpid = dxg_procs.get(dinfo.get("DxgProcess"), dinfo.get("etl_pid", cinfo["pid"]))
            return {"node": cinfo["NodeOrdinal"], "pid": rpid, "proc": proc_names.get(rpid, f"pid:{rpid}"), "hdev": cinfo["hDevice"], "dxgproc": dinfo.get("DxgProcess"), "known": True}
        rpid = ctx_pid_from_178.get(hctx)
        return {"node": None, "pid": rpid, "proc": proc_names.get(rpid, f"pid:{rpid}" if rpid else "unknown"), "hdev": None, "dxgproc": pid_to_dxgproc.get(rpid), "known": False}

    hung_540_fences = set()
    for t in tdr_540:
        for f in range(t[4] + 1, t[5] + 1):
            hung_540_fences.add((t[2], f))

    # Filter Node 0 (ptype==0 when node is None)
    n0_subs = [(r, ctx_info(r[3])) for r in submits_175 if (ctx_info(r[3])["node"] == 0 or (ctx_info(r[3])["node"] is None and r[5] == 0))]
    n0_comp_map = {(r[1], r[3], r[4]): r for r in comps_176}
    n0_comps = sorted([(r[0], r[1], r[3], r[4]) for r in comps_176 if ctx_info(r[1])["node"] in (0, None) and r[2] == 0], key=lambda x: x[0])

    p22_i = pg_i = al_i = pw_i = nc_i = 0
    last_comp_ts = None
    fstate = {}
    ctx_cnt = Counter()
    prev_hctx = None
    prev_ts = None

    sw_ok = []
    sw_hung = []
    same_ok = []
    same_hung = []

    for idx, (r, ci) in enumerate(n0_subs):
        ts, pid, tid, hctx, hqctx, ptype, sub_id, qseq, pdma, qstat = r
        ctx_cnt[hctx] += 1
        cidx = ctx_cnt[hctx]
        is_sw = (prev_hctx is not None and hctx != prev_hctx)
        is_hung = (0, sub_id) in hung_540_fences

        while nc_i < len(n0_comps) and n0_comps[nc_i][0] <= ts:
            last_comp_ts = n0_comps[nc_i][0]
            nc_i += 1
        while pw_i < len(power_events) and power_events[pw_i][0] <= ts:
            pe = power_events[pw_i]
            fstate[pe[2]] = pe[3]
            pw_i += 1

        # 22 between prev_ts (or ts-5ms) and ts
        w22 = max(prev_ts or (ts - 50_000), ts - 50_000)
        while p22_i < len(preempt_22) and preempt_22[p22_i][0] < w22:
            p22_i += 1
        j = p22_i
        p22_for_ctx = []
        while j < len(preempt_22) and preempt_22[j][0] <= ts:
            if preempt_22[j][1] == hctx:
                p22_for_ctx.append(preempt_22[j][2])
            j += 1

        # Paging within 50ms
        w50 = ts - 500_000
        while pg_i < len(paging_events) and paging_events[pg_i][0] < w50:
            pg_i += 1
        j = pg_i
        pg_all = Counter()
        pg_self = Counter()
        dxgp = ci["dxgproc"]
        while j < len(paging_events) and paging_events[j][0] <= ts:
            pe_ts, pe_eid, pe_obj, _ = paging_events[j]
            pg_all[pe_eid] += 1
            if (pe_eid in (309, 310) and dxgp and pe_obj == dxgp) or (pe_eid == 322 and ci["hdev"] and pe_obj == ci["hdev"]):
                pg_self[pe_eid] += 1
            j += 1

        while al_i < len(alloc_events) and alloc_events[al_i][0] < w50:
            al_i += 1
        j = al_i
        al_all = 0
        al_self = 0
        while j < len(alloc_events) and alloc_events[j][0] <= ts:
            al_all += 1
            if (ci["hdev"] and alloc_events[j][3] == ci["hdev"]) or (dxgp and alloc_events[j][2] == dxgp) or (ci["pid"] and alloc_events[j][2] == ci["pid"]):
                al_self += 1
            j += 1

        q178 = queues_178.get((hctx, qseq), {})
        # Check if next Node 0 submit is same hctx within 5ms (2-packet pair)
        has_pair_next = (idx + 1 < len(n0_subs) and n0_subs[idx+1][0][3] == hctx and (n0_subs[idx+1][0][0] - ts) <= 50_000)

        rec = {
            "at": fmt(ts), "fence": sub_id, "seq": qseq, "ptype": ptype,
            "hctx": hex(hctx), "prev_hctx": hex(prev_hctx) if prev_hctx else None,
            "proc": ci["proc"], "pid": ci["pid"], "cidx": cidx,
            "first_on_ctx": cidx == 1,
            "idle_us": (ts - last_comp_ts) / 10.0 if last_comp_ts else None,
            "since_prev_us": (ts - prev_ts) / 10.0 if prev_ts else None,
            "p22": p22_for_ctx, "pg_all": dict(pg_all), "pg_self": dict(pg_self),
            "al_all": al_all, "al_self": al_self, "fstate": dict(fstate),
            "dsz": q178.get("dsz"), "pres": q178.get("pres"), "has_pair_next": has_pair_next,
        }
        if is_sw:
            (sw_hung if is_hung else sw_ok).append(rec)
        else:
            (same_hung if is_hung else same_ok).append(rec)
        prev_hctx = hctx
        prev_ts = ts

    def summarize(lst):
        if not lst:
            return {"n": 0}
        idles = sorted(x["idle_us"] for x in lst if x["idle_us"] is not None)
        return {
            "n": len(lst),
            "first_on_ctx": sum(1 for x in lst if x["first_on_ctx"]),
            "idle_min_us": idles[0] if idles else None,
            "idle_p50_us": idles[len(idles)//2] if idles else None,
            "idle_p90_us": idles[int(len(idles)*0.9)] if idles else None,
            "idle_max_us": idles[-1] if idles else None,
            "idle_ge_500us": sum(1 for x in idles if x >= 500),
            "idle_ge_10ms": sum(1 for x in idles if x >= 10_000),
            "idle_ge_1s": sum(1 for x in idles if x >= 1_000_000),
            "had_p22_2": sum(1 for x in lst if 2 in x["p22"]),
            "had_p22_3": sum(1 for x in lst if 3 in x["p22"]),
            "had_p22_15": sum(1 for x in lst if 15 in x["p22"]),
            "had_pg_all_309": sum(1 for x in lst if 309 in x["pg_all"]),
            "had_pg_self_309": sum(1 for x in lst if 309 in x["pg_self"]),
            "had_alloc_self": sum(1 for x in lst if x["al_self"] > 0),
            "had_pair_next": sum(1 for x in lst if x["has_pair_next"]),
        }

    print(f"\n================ {tag} (trace: {fmt(first_ts)} .. {fmt(last_ts)}, dur={(last_ts-first_ts)/1e7:.3f}s) ================")
    print(f"  540 count={len(tdr_540)} | Node0: total={len(n0_subs)} sw_ok={len(sw_ok)} sw_hung={len(sw_hung)} same_ok={len(same_ok)} same_hung={len(same_hung)}")
    print("  sw_ok summary:  ", json.dumps(summarize(sw_ok)))
    print("  sw_hung records:")
    for r in sw_hung:
        print("   ", json.dumps(r))
    print("  same_hung records:")
    for r in same_hung:
        print("   ", json.dumps(r))

    # Print context history for specific hung contexts that had cidx > 1 (desktop_dec4 0xffff8400971edde0, explorer_ab_driven_nov25 0xffff8705ea4dade0)
    for r in sw_hung:
        if r["cidx"] > 1:
            target_hex = r["hctx"]
            hist = [x for x in (sw_ok + sw_hung + same_ok + same_hung) if x["hctx"] == target_hex]
            hist.sort(key=lambda x: x["fence"])
            print(f"  --- Context history for {target_hex} ({r['proc']}) count={len(hist)} ---")
            for hx in hist:
                print(f"    cidx={hx['cidx']:2d} {hx['at']} fence={hx['fence']} seq={hx['seq']:5d} prev={hx['prev_hctx']} idle={hx['idle_us']} p22={hx['p22']} dsz={hx['dsz']} hung={hx in sw_hung or hx in same_hung}")

    # For explorer_ab_driven_nov25 Hang #1 (550646->550648), print earliest Node 0 submits
    if tag == "explorer_ab_driven_nov25":
        print("  --- Earliest 5 Node0 submits in explorer_ab_driven_nov25 ---")
        for r, ci in n0_subs[:5]:
            print(f"    {fmt(r[0])} fence={r[6]} seq={r[7]} hctx={hex(r[3])} proc={ci['proc']}")

    # For NFSU, print full Speed.exe lifecycle & causal chain
    if target_pid is not None:
        print(f"  === NFSU PID={target_pid} CAUSAL CHAIN ===")
        evts = []
        for ts, eid, pid, tid, dxgp, proc_id, fl in proc_evts:
            if proc_id == target_pid:
                evts.append((ts, f"PROC_{eid}", f"dxgproc={hex(dxgp)} fl={fl}"))
        t_devs = {hdev for ts, eid, pid, tid, hp, ct, hdev, dto, dp in dev_evts if hp == target_pid or pid == target_pid}
        t_ctxs = {hctx for ts, eid, pid, tid, hdev, node, fl, hctx in ctx_evts if hdev in t_devs or pid == target_pid}
        for ts, eid, pid, tid, hp, ct, hdev, dto, dp in dev_evts:
            if hdev in t_devs:
                evts.append((ts, f"DEV_{eid}", f"hdev={hex(hdev)} ctype={ct} dis_to={dto}"))
        for ts, eid, pid, tid, hdev, node, fl, hctx in ctx_evts:
            if hctx in t_ctxs:
                evts.append((ts, f"CTX_{eid}", f"hctx={hex(hctx)} hdev={hex(hdev)} node={node} fl={fl}"))
        for (hctx, qseq), q in queues_178.items():
            if hctx in t_ctxs or q["pid"] == target_pid:
                evts.append((q["ts"], "Q_178", f"hctx={hex(hctx)} pt={q['ptype']} seq={qseq} dsz={q['dsz']} allocs={q['allocs']} pres={q['pres']}"))
        for ts, pid, tid, hctx, hqctx, pt, fid, qseq, pdma, qstat in submits_175:
            if hctx in t_ctxs:
                evts.append((ts, "DMA_175", f"hctx={hex(hctx)} pt={pt} fence={fid} seq={qseq}"))
        for ts, hctx, pt, cid, qseq, pre in comps_176:
            if hctx in t_ctxs:
                evts.append((ts, "DMA_176", f"hctx={hex(hctx)} pt={pt} fence={cid} seq={qseq} pre={pre}"))
        for ts, pid, tid, hctx, pt, cid, qseq, it, qs, va, pff in notifs_177:
            if hctx in t_ctxs:
                evts.append((ts, "DMA_177", f"hctx={hex(hctx)} pt={pt} fence={cid} seq={qseq} it={it} qs={qs}"))
        for ts, pid, tid, hctx, pt, qseq, pre, tout in qstop_180:
            if hctx in t_ctxs:
                evts.append((ts, "Q_180", f"hctx={hex(hctx)} pt={pt} seq={qseq} pre={pre} tout={tout}"))
        for ts, pid, tid, dev, fum, rsn in err_467:
            if dev in t_devs or pid == target_pid:
                evts.append((ts, "ERR_467", f"hdev={hex(dev)} um={fum} reason={rsn}"))
        for ts, pid, tid, dev, st in getdevstate_182:
            if dev in t_devs or pid == target_pid:
                evts.append((ts, "STATE_182", f"hdev={hex(dev)} state={st}"))
        for ts, adp, node, eng, comp, sub in tdr_540:
            evts.append((ts, "TDR_540", f"node={node}/{eng} comp={comp} sub={sub}"))
        for ts, fl in tdr_547:
            evts.append((ts, "TDR_547", f"flags={fl}"))
        for ts, fl, st in tdr_548:
            evts.append((ts, "TDR_548", f"flags={fl} status={hex(st)}"))
        evts.sort(key=lambda x: x[0])
        print(f"    Total Speed.exe+TDR events={len(evts)}, DXGI events={len(dxgi_evts)}, t_devs={[hex(x) for x in t_devs]}, t_ctxs={len(t_ctxs)}")
        for ts, kind, det in evts[:80]:
            print(f"    {fmt(ts)} {kind:10s} {det}")
        if len(evts) > 80:
            print(f"    ... ({len(evts) - 80} more) ... last 25:")
            for ts, kind, det in evts[-25:]:
                print(f"    {fmt(ts)} {kind:10s} {det}")

if __name__ == "__main__":
    for tag, p_str, tpid in ETLS:
        run_one(tag, p_str, tpid)
