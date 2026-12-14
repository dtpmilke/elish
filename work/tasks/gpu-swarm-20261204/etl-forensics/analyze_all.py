import ctypes as c
import json
from collections import Counter, defaultdict
from datetime import datetime, timedelta, timezone
from pathlib import Path
from struct import unpack_from
from uuid import UUID

EPOCH = datetime(1601, 1, 1, tzinfo=timezone.utc)
TZ = timezone(timedelta(hours=4))

def fmt(ticks):
    return (EPOCH + timedelta(microseconds=ticks // 10)).astimezone(TZ).isoformat()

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
        ("header", EventHeader),
        ("buffer_context", c.c_uint32),
        ("extended_count", c.c_uint16),
        ("data_size", c.c_uint16),
        ("extended_data", c.c_void_p),
        ("data", c.c_void_p),
        ("context", c.c_void_p),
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
PERF = UUID("ce1dbfb4-137e-4da6-87b0-3f59aa102cbc").bytes_le
IMAGE = UUID("2cb15d1d-5fc1-11d2-abe1-00a0c911f518").bytes_le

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

def read_wstr_at(buf, off):
    end = off
    while end + 1 < len(buf):
        if buf[end] == 0 and buf[end + 1] == 0:
            break
        end += 2
    return buf[off:end].decode("utf-16-le", errors="replace")

def parse_proc_name(payload):
    # Kernel Process Event (3d6fa8d0): UniqueProcessKey(Q), ProcessId(I), ParentId(I), SessionId(I), ExitStatus(I), DirectoryTableBase(Q), UserSID(var), ImageFileName(ascii)...
    # Actually simplest: look for .exe ASCII string inside payload
    if len(payload) < 36:
        return None
    pid = unpack_from("<I", payload, 8)[0]
    # Find null-terminated ASCII filename after SID
    # Or scan for printable ASCII ending in .exe or System
    idx = payload.find(b".exe\x00")
    if idx != -1:
        start = idx
        while start > 0 and 32 <= payload[start - 1] < 127:
            start -= 1
        return pid, payload[start:idx+4].decode("ascii", errors="replace")
    return pid, None

def analyze_etl(tag, path_str, target_pid):
    path = Path(path_str)
    proc_names = {0: "Idle", 4: "System"}
    dxg_procs = {}       # DxgProcess -> pid
    devices = {}         # hDevice -> dict
    contexts = {}        # hContext -> dict
    nodes = {}           # NodeOrdinal -> dict
    paging_node = None
    assoc_sch = {}       # pSchObject -> pDxgObject

    submits_175 = []     # all 175
    comps_176 = []       # all 176
    notifs_177 = []      # all 177
    queues_178 = []      # all 178 (or subset)
    qinfo_179 = []       # all 179
    qstop_180 = []       # all 180
    preempt_22 = []      # all 22
    tdr_540 = []
    tdr_547 = []
    tdr_548 = []
    err_467 = []
    power_events = []    # 203..209, 222, 223, 228, 257, 468
    paging_events = []   # 309, 310, 312, 322, 323, 338, 339, 523, 524
    alloc_events = []    # 33, 36
    ctx_lifecycle = []   # 30, 31, 32
    dev_lifecycle = []   # 27, 28, 29
    proc_lifecycle = []  # 471, 473, 491
    other_dxg = []       # 181, 182, 247, 248, 294, 295, 297, 300, 360, 428, 429, 551, 552, 553
    dxgi_target = []
    isrs = []
    modules = {}

    @RecordCallback
    def cb(rec_ptr):
        nonlocal paging_node
        rec = rec_ptr.contents
        h = rec.header
        prov = bytes(h.ProviderId)
        ts = h.TimeStamp
        pid = h.ProcessId
        tid = h.ThreadId
        eid = h.EventId

        if prov == PROC:
            if h.Flags & 0x40 and rec.data and rec.data_size >= 36:
                pl = c.string_at(rec.data, rec.data_size)
                res = parse_proc_name(pl)
                if res and res[1]:
                    proc_names[res[0]] = res[1]
            return

        if prov == IMAGE:
            if h.Flags & 0x40 and rec.data and rec.data_size >= 16:
                pl = c.string_at(rec.data, rec.data_size)
                for mod in ("qcdxkm8250.sys", "dxgkrnl.sys", "dxgmms2.sys"):
                    enc = mod.encode("utf-16-le")
                    if enc in pl.lower():
                        base, sz = unpack_from("<QQ", pl)
                        modules[mod] = (base, sz)
            return

        if prov == PERF:
            op = h.DescriptorRemainder[3]
            if op == 67 and (h.Flags & 0x40) and rec.data and rec.data_size >= 18:
                pl = c.string_at(rec.data, rec.data_size)
                _, routine, claimed, vec = unpack_from("<QQBB", pl)
                isrs.append((ts, routine, claimed, vec))
            return

        if prov == DXGI:
            if target_pid is not None and pid == target_pid:
                dxgi_target.append((ts, eid, tid, rec.data_size))
            return

        if prov != DXG:
            return

        if not (h.Flags & 0x40) or not rec.data:
            return
        pl = c.string_at(rec.data, rec.data_size)
        ver = h.DescriptorRemainder[0]

        if eid == 175 and len(pl) >= 40:
            hctx, hqctx, ptype, sub_id, qseq, pdma, qstat = unpack_from("<QQIQIQI", pl)
            submits_175.append((ts, pid, tid, hctx, hqctx, ptype, sub_id, qseq, pdma, qstat))
        elif eid == 176 and len(pl) >= 28:
            hctx, ptype, comp_id, qseq, preempted = unpack_from("<QIQII", pl)
            comps_176.append((ts, pid, tid, hctx, ptype, comp_id, qseq, preempted))
        elif eid == 177 and len(pl) >= 48:
            hctx, ptype, comp_id, qseq, itype, qstat, va, pff, fproc = unpack_from("<QIQIIIQIQ", pl)
            notifs_177.append((ts, pid, tid, hctx, ptype, comp_id, qseq, itype, qstat, va, pff, fproc))
        elif eid == 178 and len(pl) >= 40:
            hctx, ptype, qseq, dsz, alen, plen, pres, hdma, pqp = unpack_from("<QIIQIIIQQ", pl)
            queues_178.append((ts, pid, tid, hctx, ptype, qseq, dsz, alen, plen, pres, pqp))
        elif eid == 179 and len(pl) >= 16:
            hctx, ptype, qseq = unpack_from("<QII", pl)
            qinfo_179.append((ts, pid, tid, hctx, ptype, qseq))
        elif eid == 180 and len(pl) >= 32:
            hctx, ptype, qseq, pre, tout, pqp = unpack_from("<QIIIIQ", pl)
            qstop_180.append((ts, pid, tid, hctx, ptype, qseq, pre, tout, pqp))
        elif eid == 22 and len(pl) >= 12:
            hctx, res = unpack_from("<QI", pl)
            preempt_22.append((ts, pid, tid, hctx, res))
        elif eid == 540 and len(pl) >= 36:
            adp, node, eng, comp, sub, psusp, rint = unpack_from("<QIIQQII", pl)
            tdr_540.append((ts, pid, tid, adp, node, eng, comp, sub, psusp, rint))
        elif eid == 547 and len(pl) >= 12:
            adp, flags = unpack_from("<QI", pl)
            tdr_547.append((ts, pid, tid, adp, flags))
        elif eid == 548 and len(pl) >= 16:
            adp, flags, status = unpack_from("<QII", pl)
            tdr_548.append((ts, pid, tid, adp, flags, status))
        elif eid == 467 and len(pl) >= 16:
            dxgdev, from_um, reason = unpack_from("<QII", pl)
            err_467.append((ts, pid, tid, dxgdev, from_um, reason))
        elif eid in (30, 31, 32) and len(pl) >= 64:
            hdev, node, eng_aff, dmasz, segset, privsz, allocsz, patchsz, flags, hctx, ctxh, parent = unpack_from("<QIIIIIIIIQQQ", pl)
            ctx_lifecycle.append((ts, eid, pid, tid, hdev, node, eng_aff, flags, hctx, ctxh, parent))
            if eid in (30, 32):
                contexts[hctx] = {
                    "hDevice": hdev, "NodeOrdinal": node, "EngineAffinity": eng_aff,
                    "Flags": flags, "ContextHandle": ctxh, "ParentDxgContext": parent,
                    "created_ts": ts, "created_eid": eid, "pid": pid, "destroyed_ts": None,
                }
            elif eid == 31 and hctx in contexts:
                contexts[hctx]["destroyed_ts"] = ts
        elif eid in (27, 28, 29) and len(pl) >= 60:
            hproc_id, adp, ctype, hdev, req_vs, dis_to, hthunk, dxgproc, hostdev, vgpu = unpack_from("<QQIQIIIQIQ", pl)
            dev_lifecycle.append((ts, eid, pid, tid, hproc_id, adp, ctype, hdev, req_vs, dis_to, dxgproc))
            if eid in (27, 29):
                devices[hdev] = {
                    "hProcessId": hproc_id, "ClientType": ctype, "DisableGpuTimeout": dis_to,
                    "DxgProcess": dxgproc, "created_ts": ts, "created_eid": eid, "etl_pid": pid, "destroyed_ts": None,
                }
            elif eid == 28 and hdev in devices:
                devices[hdev]["destroyed_ts"] = ts
        elif eid in (471, 473, 491) and len(pl) >= 24:
            dxgproc, proc_id, host_h, pflags = unpack_from("<QQII", pl)
            proc_lifecycle.append((ts, eid, pid, tid, dxgproc, proc_id, pflags))
            if eid in (471, 491):
                dxg_procs[dxgproc] = proc_id
        elif eid == 433 and len(pl) >= 32:
            pdxg, psch, hkmd, hos = unpack_from("<QQQQ", pl)
            assoc_sch[psch] = pdxg
        elif eid == 250 and len(pl) >= 18:
            adp, node, etype = unpack_from("<QII", pl)
            fname = read_wstr_at(pl, 16)
            nodes[node] = {"EngineType": etype, "FriendlyName": fname}
        elif eid == 26 and len(pl) >= 92:
            # PagingNode is at offset: Q(8)+Q(8)+I(4)+Q(8)+I(4)+Q(8)+6*I(24)+4*B(4)+3*I(12) = 80
            paging_node = unpack_from("<I", pl, 80)[0]
        elif eid in (203, 209, 257) and len(pl) >= 16:
            adp, comp_idx, state = unpack_from("<QII", pl)
            power_events.append((ts, eid, pid, comp_idx, state))
        elif eid in (204, 205, 206, 207, 208) and len(pl) >= 12:
            adp, comp_idx = unpack_from("<QI", pl)
            power_events.append((ts, eid, pid, comp_idx, None))
        elif eid == 222 and len(pl) >= 44:
            adp, comp_idx, ctype, ctid, nstates = unpack_from("<QIIII", pl)
            # ControlGuid 16 bytes at 24..40, Name at 40
            name = read_wstr_at(pl, 40)
            after_name = 40 + (len(name) + 1) * 2
            if after_name + 16 <= len(pl):
                fl, cur_f, cur_lat = unpack_from("<IIQ", pl, after_name)
                power_events.append((ts, eid, pid, comp_idx, (name, cur_f, nstates)))
        elif eid == 468 and len(pl) >= 48:
            adp, node, paidx, freq = unpack_from("<QIIQ", pl)
            power_events.append((ts, eid, pid, node, freq))
        elif eid == 309 and len(pl) >= 104:
            adp, hdma, cont, halloc, pt_lvl, pt_addr, seg, nent = unpack_from("<QQIQIIQI", pl)
            # FirstPteVirtualAddress is near end: skip Q(8)+Q(8)+I(4)+I(4)+Q(8)+Q(8)+Q(8)+I(4) = 52 -> off 44+52 = 96
            hproc, umode, first_va = unpack_from("<QIQ", pl, 84)
            paging_events.append((ts, eid, pid, tid, hproc, pt_lvl, nent, first_va))
        elif eid == 310 and len(pl) >= 60:
            adp, hdma, cont, halloc, seg, soff, hproc, sva, eva = unpack_from("<QQIQIQQQQ", pl)
            paging_events.append((ts, eid, pid, tid, hproc, sva, eva))
        elif eid in (322, 323) and len(pl) >= 40:
            obj, pq, pqp, seqid, op = unpack_from("<QQQQI", pl)
            paging_events.append((ts, eid, pid, tid, obj, op, seqid))
        elif eid in (338, 339):
            paging_events.append((ts, eid, pid, tid, unpack_from("<Q", pl)[0] if len(pl) >= 8 else 0))
        elif eid in (523, 524):
            paging_events.append((ts, eid, pid, tid, unpack_from("<Q", pl)[0] if len(pl) >= 8 else 0))
        elif eid == 33 and len(pl) >= 32:
            hproc, hdev, adp, fl, asz = unpack_from("<QQQIQ", pl)
            alloc_events.append((ts, eid, pid, hproc, hdev, asz, fl))
        elif eid == 36 and len(pl) >= 32:
            hproc, hdev, adp, vm_a = unpack_from("<QQQQ", pl)
            alloc_events.append((ts, eid, pid, hproc, hdev, vm_a, 0))
        elif eid in (182, 247, 248, 294, 295, 297, 300, 360, 428, 429, 551, 552, 553):
            first_q = unpack_from("<Q", pl)[0] if len(pl) >= 8 else 0
            second_i = unpack_from("<I", pl, 8)[0] if len(pl) >= 12 else 0
            other_dxg.append((ts, eid, pid, tid, first_q, second_i, pl[:32].hex()))

    lf = TraceLogfile()
    lf.LogFileName = str(path.resolve())
    lf.ProcessTraceMode = 0x10000000
    lf.EventRecordCallback = cb
    handle = advapi.OpenTraceW(c.byref(lf))
    if handle == 0xFFFFFFFFFFFFFFFF:
        raise c.WinError(c.get_last_error())
    try:
        st = advapi.ProcessTrace(c.byref(c.c_uint64(handle)), 1, None, None)
        if st:
            raise c.WinError(st)
    finally:
        advapi.CloseTrace(handle)

    # Sort all streams by timestamp
    submits_175.sort(key=lambda x: x[0])
    comps_176.sort(key=lambda x: x[0])
    notifs_177.sort(key=lambda x: x[0])
    preempt_22.sort(key=lambda x: x[0])
    power_events.sort(key=lambda x: x[0])
    paging_events.sort(key=lambda x: x[0])
    alloc_events.sort(key=lambda x: x[0])
    tdr_540.sort(key=lambda x: x[0])

    # Resolve context -> pid/node
    def ctx_info(hctx):
        cinfo = contexts.get(hctx)
        if not cinfo:
            return {"node": None, "pid": None, "proc": "unknown", "flags": None}
        dinfo = devices.get(cinfo["hDevice"], {})
        real_pid = dxg_procs.get(dinfo.get("DxgProcess"), dinfo.get("etl_pid", cinfo["pid"]))
        return {
            "node": cinfo["NodeOrdinal"],
            "pid": real_pid,
            "proc": proc_names.get(real_pid, f"pid:{real_pid}"),
            "flags": cinfo["Flags"],
            "hDevice": cinfo["hDevice"],
            "created_ts": cinfo["created_ts"],
            "destroyed_ts": cinfo["destroyed_ts"],
        }

    # Build lookup for completions (177/176) by (hContext, uliSubmissionId, ulQueueSubmitSequence)
    comp176_map = {}
    for row in comps_176:
        ts, pid, tid, hctx, ptype, cid, qseq, pre = row
        comp176_map[(hctx, cid, qseq)] = row
    notif177_map = defaultdict(list)
    for row in notifs_177:
        ts, pid, tid, hctx, ptype, cid, qseq, itype, qstat, va, pff, fproc = row
        notif177_map[(hctx, cid, qseq)].append(row)

    # Identify hung fences from 540 events
    hung_fences = set()
    for t in tdr_540:
        for f in range(t[6] + 1, t[7] + 1):
            hung_fences.add((t[4], f)) # (node, fence)

    # Analyze Node 0 submits (include unknown contexts only if packet_type==0 and fence fits Node 0 monotonic sequence, or log separately)
    node0_submits = []
    other_submits = []
    for row in submits_175:
        ts, pid, tid, hctx, hqctx, ptype, sub_id, qseq, pdma, qstat = row
        ci = ctx_info(hctx)
        if ci["node"] == 0 or (ci["node"] is None and ptype == 0):
            node0_submits.append((row, ci))
        else:
            other_submits.append((row, ci))

    # Index helper pointers for fast sliding-window lookup before each Node 0 submit
    p22_idx = 0
    pg_idx = 0
    al_idx = 0
    pw_idx = 0
    ot_idx = 0
    latest_fstate = {} # comp_idx -> state

    # Track last Node 0 completion time up to ts
    n0_comp_idx = 0
    n0_comps = sorted(
        [(r[0], r[3], r[5], r[6]) for r in comps_176 if ctx_info(r[3])["node"] in (0, None)],
        key=lambda x: x[0]
    )
    last_n0_comp_ts = None

    ctx_submit_counts = Counter()
    prev_hctx = None
    prev_sub_ts = None
    prev_sub_fence = None

    switch_records = []
    same_ctx_records = []

    for i, (row, ci) in enumerate(node0_submits):
        ts, pid, tid, hctx, hqctx, ptype, sub_id, qseq, pdma, qstat = row
        ctx_submit_counts[hctx] += 1
        c_idx = ctx_submit_counts[hctx]
        is_switch = (prev_hctx is not None and hctx != prev_hctx)

        while n0_comp_idx < len(n0_comps) and n0_comps[n0_comp_idx][0] <= ts:
            last_n0_comp_ts = n0_comps[n0_comp_idx][0]
            n0_comp_idx += 1

        while pw_idx < len(power_events) and power_events[pw_idx][0] <= ts:
            pe = power_events[pw_idx]
            if pe[1] in (203, 209, 257):
                latest_fstate[pe[3]] = (pe[4], pe[0])
            elif pe[1] == 222 and isinstance(pe[4], tuple):
                latest_fstate[pe[3]] = (pe[4][1], pe[0])
            pw_idx += 1

        # Count 22 events in [prev_sub_ts or ts-50ms, ts]
        win_lo = max(prev_sub_ts or (ts - 500_000), ts - 500_000)
        while p22_idx < len(preempt_22) and preempt_22[p22_idx][0] < win_lo:
            p22_idx += 1
        j = p22_idx
        p22_list = []
        while j < len(preempt_22) and preempt_22[j][0] <= ts:
            p22_list.append((preempt_22[j][4], preempt_22[j][3] == hctx, preempt_22[j][3] == prev_hctx))
            j += 1

        # Paging events in [ts - 50ms, ts]
        pg_lo = ts - 500_000
        while pg_idx < len(paging_events) and paging_events[pg_idx][0] < pg_lo:
            pg_idx += 1
        j = pg_idx
        pg_counts = Counter()
        while j < len(paging_events) and paging_events[j][0] <= ts:
            pg_counts[paging_events[j][1]] += 1
            j += 1

        # Paging node (Node != 0) 175s in [ts - 50ms, ts]
        while ot_idx < len(other_submits) and other_submits[ot_idx][0][0] < pg_lo:
            ot_idx += 1
        j = ot_idx
        other_175_cnt = 0
        while j < len(other_submits) and other_submits[j][0][0] <= ts:
            other_175_cnt += 1
            j += 1

        # Alloc events in [ts - 50ms, ts]
        while al_idx < len(alloc_events) and alloc_events[al_idx][0] < pg_lo:
            al_idx += 1
        j = al_idx
        alloc_cnt = 0
        while j < len(alloc_events) and alloc_events[j][0] <= ts:
            alloc_cnt += 1
            j += 1

        c176 = comp176_map.get((hctx, sub_id, qseq))
        n177 = notif177_map.get((hctx, sub_id, qseq), [])
        qstats_177 = [x[8] for x in n177]
        hung = (0, sub_id) in hung_fences or (2 in qstats_177)

        idle_gap_us = (ts - last_n0_comp_ts) / 10.0 if last_n0_comp_ts is not None else None
        since_prev_us = (ts - prev_sub_ts) / 10.0 if prev_sub_ts is not None else None
        dur_to_comp_us = (c176[0] - ts) / 10.0 if c176 else None

        rec = {
            "ts": ts, "at": fmt(ts), "fence": sub_id, "seq": qseq, "ptype": ptype,
            "hctx": hex(hctx), "prev_hctx": hex(prev_hctx) if prev_hctx else None,
            "proc": ci["proc"], "pid": ci["pid"], "node": ci["node"],
            "ctx_submit_idx": c_idx, "first_on_ctx": c_idx == 1,
            "is_switch": is_switch, "hung": hung,
            "idle_gap_us": idle_gap_us, "since_prev_us": since_prev_us,
            "dur_to_comp_us": dur_to_comp_us,
            "qstats_177": qstats_177,
            "p22_results": [x[0] for x in p22_list],
            "paging_50ms": dict(pg_counts),
            "other_node_175_50ms": other_175_cnt,
            "alloc_50ms": alloc_cnt,
            "fstate": {str(k): v[0] for k, v in latest_fstate.items()},
        }
        if is_switch:
            switch_records.append(rec)
        else:
            same_ctx_records.append(rec)

        prev_hctx = hctx
        prev_sub_ts = ts
        prev_sub_fence = sub_id

    # Summarize context switches: succeeded vs hung
    ok_sw = [r for r in switch_records if not r["hung"]]
    hung_sw = [r for r in switch_records if r["hung"]]

    def stats(lst, key):
        vals = sorted(x[key] for x in lst if x[key] is not None)
        if not vals:
            return None
        return {
            "n": len(vals), "min": vals[0], "p50": vals[len(vals)//2],
            "p90": vals[int(len(vals)*0.9)], "max": vals[-1],
        }

    # Build exact timelines around each 540
    timelines = []
    for idx540, t540 in enumerate(tdr_540):
        ts540, _, _, adp, node, eng, comp_f, sub_f, psusp, rint = t540
        stuck_rows = [r for r, ci in node0_submits if comp_f < r[6] <= sub_f]
        first_stuck_ts = min(r[0] for r in stuck_rows) if stuck_rows else ts540
        last_stuck_ts = max(r[0] for r in stuck_rows) if stuck_rows else ts540
        # Find corresponding 177s
        stuck_177 = []
        for r in stuck_rows:
            stuck_177.extend(notif177_map.get((r[3], r[6], r[7]), []))
        t177_max = max((x[0] for x in stuck_177), default=ts540)

        # Collect window A: [first_stuck_ts - 500ms .. first_stuck_ts + 2500ms]
        # Collect window B: [ts540 - 100ms .. t177_max + 500ms]
        def collect_window(w_lo, w_hi):
            evts = []
            for r, ci in node0_submits:
                if w_lo <= r[0] <= w_hi:
                    evts.append((r[0], "DXG_175", {"node": ci["node"], "proc": ci["proc"], "pid": ci["pid"], "hctx": hex(r[3]), "ptype": r[5], "fence": r[6], "seq": r[7]}))
            for r, ci in other_submits:
                if w_lo <= r[0] <= w_hi:
                    evts.append((r[0], "DXG_175_OTHER", {"node": ci["node"], "proc": ci["proc"], "pid": ci["pid"], "hctx": hex(r[3]), "ptype": r[5], "fence": r[6], "seq": r[7]}))
            for r in comps_176:
                if w_lo <= r[0] <= w_hi:
                    evts.append((r[0], "DXG_176", {"hctx": hex(r[3]), "ptype": r[4], "fence": r[5], "seq": r[6], "preempted": r[7]}))
            for r in notifs_177:
                if w_lo <= r[0] <= w_hi:
                    evts.append((r[0], "DXG_177", {"hctx": hex(r[3]), "ptype": r[4], "fence": r[5], "seq": r[6], "itype": r[7], "qstat": r[8], "va": hex(r[9]), "pff": r[10]}))
            for r in preempt_22:
                if w_lo <= r[0] <= w_hi:
                    evts.append((r[0], "DXG_22", {"hctx": hex(r[3]), "attempt_result": r[4]}))
            for r in tdr_540:
                if w_lo <= r[0] <= w_hi:
                    evts.append((r[0], "DXG_540", {"node": r[4], "eng": r[5], "comp": r[6], "sub": r[7]}))
            for r in tdr_547:
                if w_lo <= r[0] <= w_hi:
                    evts.append((r[0], "DXG_547", {"flags": r[4]}))
            for r in tdr_548:
                if w_lo <= r[0] <= w_hi:
                    evts.append((r[0], "DXG_548", {"flags": r[4], "status": hex(r[5])}))
            for r in err_467:
                if w_lo <= r[0] <= w_hi:
                    dinfo = devices.get(r[3], {})
                    evts.append((r[0], "DXG_467", {"hDevice": hex(r[3]), "pid": dinfo.get("etl_pid"), "from_um": r[4], "reason": r[5]}))
            for r in ctx_lifecycle:
                if w_lo <= r[0] <= w_hi:
                    evts.append((r[0], f"DXG_{r[1]}", {"hDevice": hex(r[4]), "node": r[5], "hctx": hex(r[8]), "flags": r[7]}))
            for r in dev_lifecycle:
                if w_lo <= r[0] <= w_hi:
                    evts.append((r[0], f"DXG_{r[1]}", {"pid": r[2], "hDevice": hex(r[7]), "ctype": r[6], "dis_to": r[9]}))
            for r in power_events:
                if w_lo <= r[0] <= w_hi:
                    evts.append((r[0], f"DXG_{r[1]}", {"comp": r[3], "val": r[4]}))
            for r in other_dxg:
                if w_lo <= r[0] <= w_hi and r[1] != 181:
                    evts.append((r[0], f"DXG_{r[1]}", {"pid": r[2], "q0": hex(r[4]), "i8": r[5]}))
            evts.sort(key=lambda x: x[0])
            return [{"dt_ms": round((x[0] - first_stuck_ts) / 10000.0, 3), "at": fmt(x[0]), "ev": x[1], "d": x[2]} for x in evts]

        # Count 181 VSync and GPU ISRs between stuck_175..540 and 540..177
        vsync_stuck_540 = sum(1 for r in other_dxg if r[1] == 181 and first_stuck_ts <= r[0] < ts540)
        vsync_540_177 = sum(1 for r in other_dxg if r[1] == 181 and ts540 <= r[0] < t177_max)
        gpu_isrs_540_177 = []
        for ts_i, rout, cl, vec in isrs:
            if first_stuck_ts - 5_000_000 <= ts_i <= t177_max + 5_000_000:
                for mname, (mbase, msz) in modules.items():
                    if mbase <= rout < mbase + msz:
                        gpu_isrs_540_177.append((ts_i, mname, hex(rout - mbase), cl, vec))

        # Locate stuck submits index in node0_submits to inspect preceding submit & context switch
        stuck_indices = [idx for idx, (r, _) in enumerate(node0_submits) if comp_f < r[6] <= sub_f]
        prev_before_stuck = None
        if stuck_indices:
            si0 = stuck_indices[0]
            if si0 > 0:
                pr, pci = node0_submits[si0 - 1]
                pc176 = comp176_map.get((pr[3], pr[6], pr[7]))
                prev_before_stuck = {
                    "at": fmt(pr[0]), "fence": pr[6], "seq": pr[7],
                    "hctx": hex(pr[3]), "proc": pci["proc"], "pid": pci["pid"],
                    "comp_at": fmt(pc176[0]) if pc176 else None,
                    "gap_comp_to_stuck_us": (first_stuck_ts - pc176[0]) / 10.0 if pc176 else None,
                    "gap_sub_to_stuck_us": (first_stuck_ts - pr[0]) / 10.0,
                }

        # Check matching switch_records for stuck submits
        stuck_sw_info = [s for s in switch_records + same_ctx_records if comp_f < s["fence"] <= sub_f]

        # Match 547/548 in [ts540, t177_max + 5_000_000]
        m547 = [r for r in tdr_547 if ts540 <= r[0] <= ts540 + 50_000_000]
        m548 = [r for r in tdr_548 if ts540 <= r[0] <= ts540 + 50_000_000]

        timelines.append({
            "hang_index": idx540 + 1,
            "comp_fence": comp_f, "sub_fence": sub_f,
            "first_stuck_175_at": fmt(first_stuck_ts),
            "at_540": fmt(ts540),
            "at_547": fmt(m547[0][0]) if m547 else None,
            "at_548": fmt(m548[0][0]) if m548 else None,
            "at_177_max": fmt(t177_max),
            "ms_stuck_to_540": round((ts540 - first_stuck_ts) / 10000.0, 3),
            "ms_540_to_547": round((m547[0][0] - ts540) / 10000.0, 3) if m547 else None,
            "ms_547_to_548": round((m548[0][0] - m547[0][0]) / 10000.0, 3) if (m547 and m548) else None,
            "ms_548_to_177": round((t177_max - m548[0][0]) / 10000.0, 3) if m548 else None,
            "ms_540_to_177": round((t177_max - ts540) / 10000.0, 3),
            "prev_submit_before_stuck": prev_before_stuck,
            "stuck_submit_details": stuck_sw_info,
            "vsync_181_stuck_to_540": vsync_stuck_540,
            "vsync_181_540_to_177": vsync_540_177,
            "gpu_isrs_around_hang": [{"at": fmt(x[0]), "mod": x[1], "rva": x[2], "cl": x[3], "vec": x[4]} for x in gpu_isrs_540_177[:40]],
            "gpu_isrs_total_around_hang": len(gpu_isrs_540_177),
            "window_submit": collect_window(first_stuck_ts - 5_000_000, first_stuck_ts + 25_000_000),
            "window_recovery": collect_window(ts540 - 1_000_000, t177_max + 5_000_000),
        })

    # If target_pid (NFSU), build full process forensic trace
    nfsu_trace = None
    if target_pid is not None:
        t_devs = {hex(k): v for k, v in devices.items() if v["hProcessId"] == target_pid or v["etl_pid"] == target_pid}
        t_dev_ints = {k for k, v in devices.items() if v["hProcessId"] == target_pid or v["etl_pid"] == target_pid}
        t_ctxs = {hex(k): v for k, v in contexts.items() if v["hDevice"] in t_dev_ints or v["pid"] == target_pid}
        t_ctx_ints = {k for k, v in contexts.items() if v["hDevice"] in t_dev_ints or v["pid"] == target_pid}
        evts = []
        for r in proc_lifecycle:
            if r[5] == target_pid or r[2] == target_pid:
                evts.append((r[0], f"DXG_{r[1]}", {"pid": r[5], "dxgproc": hex(r[4]), "flags": r[6]}))
        for r in dev_lifecycle:
            if r[7] in t_dev_ints or r[2] == target_pid:
                evts.append((r[0], f"DXG_{r[1]}", {"hDevice": hex(r[7]), "ctype": r[6], "dis_to": r[9]}))
        for r in ctx_lifecycle:
            if r[8] in t_ctx_ints or r[4] in t_dev_ints:
                evts.append((r[0], f"DXG_{r[1]}", {"hDevice": hex(r[4]), "node": r[5], "hctx": hex(r[8]), "flags": r[7]}))
        for r in submits_175:
            if r[3] in t_ctx_ints:
                evts.append((r[0], "DXG_175", {"hctx": hex(r[3]), "node": contexts[r[3]]["NodeOrdinal"], "ptype": r[5], "fence": r[6], "seq": r[7]}))
        for r in comps_176:
            if r[3] in t_ctx_ints:
                evts.append((r[0], "DXG_176", {"hctx": hex(r[3]), "ptype": r[4], "fence": r[5], "seq": r[6], "pre": r[7]}))
        for r in notifs_177:
            if r[3] in t_ctx_ints:
                evts.append((r[0], "DXG_177", {"hctx": hex(r[3]), "ptype": r[4], "fence": r[5], "seq": r[6], "itype": r[7], "qstat": r[8]}))
        for r in queues_178:
            if r[3] in t_ctx_ints or r[1] == target_pid:
                evts.append((r[0], "DXG_178", {"hctx": hex(r[3]), "ptype": r[4], "seq": r[5], "dsz": r[6], "allocs": r[7], "pres": r[9]}))
        for r in qstop_180:
            if r[3] in t_ctx_ints:
                evts.append((r[0], "DXG_180", {"hctx": hex(r[3]), "ptype": r[4], "seq": r[5], "pre": r[6], "tout": r[7]}))
        for r in preempt_22:
            if r[3] in t_ctx_ints:
                evts.append((r[0], "DXG_22", {"hctx": hex(r[3]), "res": r[4]}))
        for r in err_467:
            if r[3] in t_dev_ints or r[1] == target_pid:
                evts.append((r[0], "DXG_467", {"hDevice": hex(r[3]), "from_um": r[4], "reason": r[5]}))
        for r in other_dxg:
            if r[2] == target_pid or (r[1] == 182 and r[4] in t_dev_ints):
                evts.append((r[0], f"DXG_{r[1]}", {"pid": r[2], "q0": hex(r[4]), "i8": r[5]}))
        for r in tdr_540:
            evts.append((r[0], "DXG_540", {"node": r[4], "comp": r[6], "sub": r[7]}))
        for r in tdr_547:
            evts.append((r[0], "DXG_547", {"flags": r[4]}))
        for r in tdr_548:
            evts.append((r[0], "DXG_548", {"flags": r[4], "status": hex(r[5])}))
        evts.sort(key=lambda x: x[0])
        nfsu_trace = {
            "pid": target_pid,
            "devices": t_devs,
            "contexts": {k: {**v, "created_at": fmt(v["created_ts"]), "destroyed_at": fmt(v["destroyed_ts"]) if v["destroyed_ts"] else None} for k, v in t_ctxs.items()},
            "dxgi_count": len(dxgi_target),
            "dxgi_events": [{"at": fmt(x[0]), "eid": x[1], "tid": x[2], "sz": x[3]} for x in dxgi_target[:50]],
            "timeline_count": len(evts),
            "timeline": [{"at": fmt(x[0]), "ev": x[1], "d": x[2]} for x in evts[:500]],
        }

    result = {
        "tag": tag,
        "file": path.name,
        "nodes": nodes,
        "paging_node": paging_node,
        "node0_total_175": len(node0_submits),
        "other_nodes_total_175": len(other_submits),
        "node0_same_ctx_count": len(same_ctx_records),
        "node0_switch_total": len(switch_records),
        "node0_switch_succeeded": len(ok_sw),
        "node0_switch_hung": len(hung_sw),
        "node0_same_ctx_hung": sum(1 for r in same_ctx_records if r["hung"]),
        "ok_switch_stats": {
            "idle_gap_us": stats(ok_sw, "idle_gap_us"),
            "since_prev_us": stats(ok_sw, "since_prev_us"),
            "dur_to_comp_us": stats(ok_sw, "dur_to_comp_us"),
            "first_on_ctx_count": sum(1 for r in ok_sw if r["first_on_ctx"]),
            "had_p22_count": sum(1 for r in ok_sw if r["p22_results"]),
            "had_309_count": sum(1 for r in ok_sw if 309 in r["paging_50ms"]),
            "had_310_count": sum(1 for r in ok_sw if 310 in r["paging_50ms"]),
            "had_other_node_175_count": sum(1 for r in ok_sw if r["other_node_175_50ms"] > 0),
        },
        "hung_switch_records": hung_sw,
        "hung_same_ctx_records": [r for r in same_ctx_records if r["hung"]],
        "timelines": timelines,
        "nfsu_trace": nfsu_trace,
    }
    out_file = OUT_DIR / f"analysis_{tag}.json"
    out_file.write_text(json.dumps(result, indent=2))
    print(f"[{tag}] n0_175={len(node0_submits)} sw_ok={len(ok_sw)} sw_hung={len(hung_sw)} same_hung={result['node0_same_ctx_hung']} 540s={len(tdr_540)} -> {out_file.name}", flush=True)

for tag, p_str, tpid in ETLS:
    analyze_etl(tag, p_str, tpid)
