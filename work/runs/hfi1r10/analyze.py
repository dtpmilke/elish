"""Decode debugger output locally. All numeric fields printed by KD are hexadecimal."""

import argparse
import itertools
import json
import re
from collections import Counter
from dataclasses import dataclass
from pathlib import Path


class TraceError(ValueError):
    pass


@dataclass(frozen=True)
class Record:
    name: str
    fields: dict
    line: int

    def matches(self, **expected):
        return all(self.fields.get(k) == v for k, v in expected.items())


PROMPT = re.compile(r"^(?:\s*[0-9a-f]+:\s*kd>\s*)*", re.IGNORECASE)
FIELD = re.compile(r"([A-Za-z_][A-Za-z0-9_]*)=(?:0x)?([0-9a-fA-F]+(?:`[0-9a-fA-F]+)*)")


def records(text, tag="R10"):
    result = []
    for line, raw in enumerate(text.splitlines(), 1):
        value = PROMPT.sub("", raw, count=1).strip()
        if not value.startswith(tag + "-"):
            continue
        label, *args = value.split()
        fields = {}
        for arg in args:
            field = FIELD.fullmatch(arg)
            if not field or field[1] in fields:
                raise TraceError(f"malformed {label} field at line {line}: {arg}")
            fields[field[1]] = int(field[2].replace("`", ""), 16)
        result.append(Record(label[len(tag) + 1 :], fields, line))
    return result


def selected(items, name, **fields):
    return [r for r in items if r.name == name and r.matches(**fields)]


def pick(items, name, **fields):
    hits = selected(items, name, **fields)
    return hits[0] if len(hits) == 1 else None


def after(items, record):
    return [r for r in items if r.line > record.line]


def between(items, start, end):
    return [r for r in items if start.line < r.line < end.line]


def need(record, *fields):
    try:
        return tuple(record.fields[k] for k in fields)
    except KeyError as e:
        raise TraceError(f"missing {e.args[0]} in {record.name} at line {record.line}") from e


def irq_evidence(items, reg, handle, peer, obj, image_base, ke_set_event):
    evidence = {
        "mdss_dsi1_lines": [],
        "target_set_calls": [],
        "target_set_returns": [],
        "route": "unresolved",
        "linked_lines": [],
        "peer_poll": [],
        "peer_fanout_lines": [],
    }
    for item in selected(items, "MDSS"):
        if need(item, "raw")[0] & 0x20:
            evidence["mdss_dsi1_lines"].append(item.line)
    if not obj or not handle:
        return evidence
    for item in selected(items, "SET", obj=obj):
        if (
            not image_base
            or not ke_set_event
            or not item.matches(callee=ke_set_event, caller=image_base + 0x101164)
        ):
            continue
        t, cpu, sp = need(item, "thread", "cpu", "sp")
        evidence["target_set_calls"].append(item.line)
        same_frame = [
            r
            for r in after(items, item)
            if r.matches(thread=t, cpu=cpu, sp=sp) and r.name in ("SET", "SETRET")
        ]
        if (
            same_frame
            and same_frame[0].name == "SETRET"
            and same_frame[0].matches(obj=obj, caller=image_base + 0x101164)
        ):
            evidence["target_set_returns"].append(same_frame[0].line)

    # The hard IRQ can run before the worker reaches the event wait. Deferred
    # delivery may run on another CPU. Cross that boundary only by pending key.
    for isr in selected(items, "ISR"):
        thread, cpu = need(isr, "thread", "cpu")
        local = [r for r in after(items, isr) if r.matches(thread=thread, cpu=cpu)]
        next_isr = next((r for r in local if r.name == "ISR"), None)
        if next_isr:
            local = [r for r in local if r.line < next_isr.line]
        mdss = pick(local, "MDSS")
        if not mdss or not (need(mdss, "raw")[0] & 0x20):
            continue
        poll = pick(after(local, mdss), "POLLREQ", display=need(mdss, "display")[0])
        if not poll:
            continue
        via_peer = poll.matches(first=peer, second=handle)
        if via_peer:
            evidence["peer_poll"].append(
                {"mdss": mdss.line, "dsipoll": poll.line, "parent_raw": mdss.fields["raw"], "child": peer}
            )
        elif not poll.matches(first=handle):
            continue
        port = 0 if via_peer else 1
        read = pick(after(local, poll), "IRQREAD", port=port, reg=reg - 0x2000 if via_peer else reg)
        if not read or not (need(read, "raw")[0] & 1 and need(read, "enables")[0] & 1):
            continue
        ack = pick(after(local, read), "IRQACK", port=port)
        if not ack or not (need(ack, "classes")[0] & 1):
            continue
        queue = pick(after(local, ack), "QUEUE")
        if not queue:
            continue
        pending, mask = need(queue, "pending", "mask")
        if not pending or not mask & 0x8000:
            continue
        keyed = [
            r
            for r in after(items, queue)
            if r.name in ("QUEUE", "DEQUEUE") and r.matches(pending=pending)
        ]
        if not keyed or keyed[0].name != "DEQUEUE" or not need(keyed[0], "mask")[0] & 0x8000:
            continue
        drain = keyed[0]
        t, c = need(drain, "thread", "cpu")
        dpc = [r for r in after(items, drain) if r.matches(thread=t, cpu=c)]
        next_drain = next((r for r in dpc if r.name == "DEQUEUE"), None)
        if next_drain:
            dpc = [r for r in dpc if r.line < next_drain.line]
        callback = pick(dpc, "DPCDONE", mask=0x8000, callback=(image_base or 0) + 0x9F760)
        if not image_base or not callback:
            continue
        sel = pick(after(dpc, callback), "SELECT", handle=handle, obj=obj, **{"class": 1})
        if not sel:
            continue
        following = next((r for r in after(dpc, sel) if r.name in ("SET", "SELECT", "DPCDONE")), None)
        if not following or following.line not in evidence["target_set_calls"]:
            continue
        route_key = "peer_fanout_lines" if via_peer else "linked_lines"
        evidence[route_key].append(
            [r.line for r in (isr, mdss, poll, read, ack, queue, drain, callback, sel, following)]
        )
    if evidence["linked_lines"]:
        evidence["route"] = "ordered_stages_with_matching_pending_and_target"
    elif evidence["peer_fanout_lines"]:
        evidence["route"] = "mdss_dsi1_peer_dsi0_ack_fanout_to_target"
    elif evidence["peer_poll"]:
        evidence["route"] = "mdss_dsi1_polled_dsi0_fanout_unresolved"
    elif evidence["target_set_calls"]:
        evidence["route"] = "target_call_observed_source_unresolved"
    elif evidence["mdss_dsi1_lines"]:
        evidence["route"] = "mdss_dsi1_observed_downstream_unresolved"
    return evidence


def analyze(text, *, entry_armed=False, image_base=None, ke_set_event=None):
    items = records(text)
    out = {
        "counts": dict(Counter(r.name for r in items)),
        "launch": "not_observed",
        "w1c": "unresolved",
        "target_object": None,
        "irq": None,
    }
    owners = {r.fields.get("owner") for r in items if "owner" in r.fields}
    if len(owners) > 1 or (owners and any("owner" not in r.fields for r in items if r.fields)):
        raise TraceError("multiple or missing run identifiers in observation")
    starts = selected(items, "PAIR_BEGIN")
    if not starts:
        return out
    begin = starts[0]
    thread, sp, job, port, mask, index, bank0, bank1, val = need(
        begin, "thread", "sp", "job", "port", "mask", "index", "dsi0", "dsi1", "value"
    )
    key = {"thread": thread, "sp": sp, "job": job}
    h0, h1 = need(begin, "h0", "h1")
    if h0 & 0xFF or h1 & 0xFF != 1 or not h0 or not h1:
        out["launch"] = "first_pair_handles_unresolved"
        return out
    if not all((thread, sp, job, bank0)) or (port, mask, index, val, bank1 - bank0) != (
        0,
        3,
        0,
        1,
        0x2000,
    ):
        out["launch"] = "first_pair_identity_unresolved"
        return out
    window = after(items, begin)
    if len(starts) > 1:
        window = between(items, begin, starts[1])
    done = pick(
        window,
        "PAIR_DONE",
        **key,
        port=port,
        mask=mask,
        index=index,
        dsi0=bank0,
        dsi1=bank1,
        value=val,
        h0=h0,
        h1=h1,
    )
    if not done:
        out["launch"] = "first_pair_missing_post_store"
        return out
    targets = [r for r in items if r.line < begin.line and r.name == "TARGET"]
    gate = pick(targets, "TARGET", thread=thread, sp=sp, h0=h0, h1=h1)
    if entry_armed and (not gate or len(targets) != 1):
        out["launch"] = "first_pair_not_bound_to_entry_gate"
        return out
    out["launch"] = "first_since_entry" if entry_armed else "first_in_observation"
    out["launch_lines"] = [begin.line, done.line]
    early = between(window, begin, done)
    # A different core can enter the interrupt handler after the second store,
    # but before the post-store breakpoint is reported. Preserve that interval
    # explicitly; those lines alone cannot establish which store preceded IRQ.
    out["between_trigger_probes"] = [
        {"line": r.line, "stage": r.name, "fields": r.fields}
        for r in early
        if r.name
        in {
            "ISR",
            "MDSS",
            "POLLREQ",
            "IRQREAD",
            "IRQACK",
            "QUEUE",
            "DEQUEUE",
            "DPCDONE",
            "SELECT",
            "SET",
            "SETRET",
        }
    ]
    window = after(window, done)
    reg = bank1 + 0x110
    gate_obj = need(gate, "obj")[0] if gate else None
    obj = gate_obj or None
    handle = h1
    out["target_object"] = obj
    out["target_source"] = "gate_table" if obj else "unresolved"
    returns = selected(window, "WAIT_RETURN", **key, handle=h1)
    late = []
    if returns:
        ret = returns[0]
        tail = after(window, ret)
        next_attempt = next(
            (
                r
                for r in tail
                if r.name == "ARM_READ" and r.matches(thread=thread, port=1, addr=reg, handle=h1)
            ),
            None,
        )
        late = [r for r in tail if not next_attempt or r.line < next_attempt.line]
        window = [r for r in window if r.line <= ret.line]
        out["wait_return"] = {"line": ret.line, "result": need(ret, "result")[0]}
    arms = [
        r
        for r in selected(window, "ARM_READ", thread=thread, port=1, addr=reg, handle=h1)
        if need(r, "classes")[0] & 1
    ]
    if arms:
        arm = arms[0]
        arm_sp, raw = need(arm, "sp", "raw")
        first_attempt = after(window, arm)
        next_arm = next(
            (
                r
                for r in first_attempt
                if r.name == "ARM_READ" and r.matches(thread=thread, port=1, addr=reg)
            ),
            None,
        )
        if next_arm:
            first_attempt = between(window, arm, next_arm)
            window = [r for r in window if r.line < next_arm.line]
        same_arm = {
            "thread": thread,
            "sp": arm_sp,
            "port": 1,
            "handle": handle,
            "addr": reg,
            "classes": need(arm, "classes")[0],
        }
        stored = pick(first_attempt, "ARM_DONE", **same_arm)
        out["w1c"] = "prearm_done_seen_store_unresolved" if raw & 1 else "clear_at_first_arm_read"
        out["arm"] = {"line": arm.line, "raw": raw}
        if stored:
            written = need(stored, "written")[0]
            out["arm"].update(store_line=stored.line, written=written)
            if (written & 3) == 3 and raw & 1:
                out["w1c"] = "done_sampled_w1c_store_completed"
                out["arm"]["competing_ack_requests"] = [
                    r.line
                    for r in between(window, arm, stored)
                    if r.name == "IRQACK" and r.matches(port=1) and need(r, "classes")[0] & 1
                ]
                if arm.matches(classes=1) and written != raw | 2:
                    out["w1c"] = "inconsistent_enable_operand"
                sample = pick(after(first_attempt, stored), "ARM_AFTER", **same_arm)
                if (
                    sample
                    and sample.line == stored.line + 1
                    and sample.matches(cpu=need(stored, "cpu")[0])
                ):
                    post = need(sample, "raw")[0]
                    out["arm"].update(debugger_after=post)
                    out["w1c"] += "_debugger_bit_still_set" if post & 1 else "_debugger_bit_clear"
    waiters = selected(window, "WAIT_OBJECT", thread=thread, handle=handle, **{"class": 1})
    if waiters:
        observed = {need(w, "obj")[0] for w in waiters}
        if len(observed) != 1 or 0 in observed or (gate_obj and gate_obj not in observed):
            out["target_source"] = "object_mismatch"
            obj = None
        else:
            obj = observed.pop()
            out["target_source"] = "gate_and_wait" if gate_obj else "wait"
        out["target_object"] = obj
    out["irq"] = irq_evidence(window, reg, handle, h0, obj, image_base, ke_set_event)
    observed = early + window
    out["irq"]["samples"] = [
        {"line": r.line, "stage": r.name, "values": {k: v for k, v in r.fields.items() if k != "owner"}}
        for r in observed
        if r.name in {"MDSS", "POLLREQ", "IRQREAD", "IRQACK"}
    ]
    if early:
        out["irq_including_unordered_trigger_interval"] = irq_evidence(
            observed, reg, handle, h0, obj, image_base, ke_set_event
        )
    if returns:
        # Include pre-return producer samples to join a late DPC to its queue.
        # Late calls are never credited to the completed wait.
        combined = irq_evidence(window + late, reg, handle, h0, obj, image_base, ke_set_event)
        out["late_after_wait_return"] = {
            "line_range": [late[0].line, late[-1].line] if late else [],
            "until": "next_DSI1_arm_or_pair_or_end_of_file",
            "target_set_calls": [n for n in combined["target_set_calls"] if n > ret.line],
            "target_set_returns": [n for n in combined["target_set_returns"] if n > ret.line],
            "linked_lines": [path for path in combined["linked_lines"] if path[-1] > ret.line],
            "peer_fanout_lines": [path for path in combined["peer_fanout_lines"] if path[-1] > ret.line],
            "mdss_dsi1_lines": [n for n in combined["mdss_dsi1_lines"] if n > ret.line],
        }
    return out


def replay_r9(folder):
    folder = Path(folder)
    archives = {}
    for path in sorted(folder.glob("D9*.log")):
        if not re.fullmatch("D9[0-9a-f]{6}", path.stem):
            continue
        text = path.read_text(encoding="utf-8-sig")
        hits = records(text, path.stem)
        waits = selected(hits, "WAIT")
        counters = [need(r, "left")[0] for r in waits]
        # Translate observations common to the two probes, leaving genuinely
        # missing fields absent. In particular f40f8 only records the branch
        # decision, and must never be translated into a pair of actual stores.
        r9_names = {
            "WAIT": "WAIT_RETURN",
            "ENABLE": "ARM_READ",
            "DISABLE": "DISARM_READ",
            "TRIGGER": "TRIGGER_BRANCH",
            "TOP": "ISR",
            "READ": "IRQREAD",
            "SET": "SET",
        }
        projected = "\n".join(
            "R10-" + r9_names[r.name] + " " + " ".join(f"{k}={v:x}" for k, v in r.fields.items())
            for r in hits
            if r.name in r9_names
        )
        live = analyze(projected)
        if live["launch"] != "not_observed" or live["target_object"] is not None:
            raise TraceError("r9 retry transcript mistaken for an r10 launch")
        archives[path.name] = {
            "counts": dict(Counter(r.name for r in hits)),
            "timeout_80c": sum(r.matches(result=0x80C) for r in waits),
            "arm_raw": dict(Counter(hex(need(r, "raw")[0]) for r in selected(hits, "ENABLE"))),
            "disarm_raw": dict(Counter(hex(need(r, "raw")[0]) for r in selected(hits, "DISABLE"))),
            "skip_trigger": sum(
                r.matches(port=1, flags=0x10, index=1) for r in selected(hits, "TRIGGER")
            ),
            "consecutive": bool(counters)
            and all((a - b) & 0xFFFFFFFF == 1 for a, b in itertools.pairwise(counters)),
            "projected_counts": live["counts"],
            "launch": live["launch"],
        }
    if not archives:
        raise TraceError("no r9 debugger windows found")
    return archives


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    source = cli.add_mutually_exclusive_group(required=True)
    source.add_argument("--r9", type=Path)
    source.add_argument("--log", type=Path)
    cli.add_argument("--entry-armed", action="store_true", help="verified external entry/arming receipt")
    cli.add_argument("--base", type=lambda x: int(x, 0))
    cli.add_argument("--ke-set-event", type=lambda x: int(x, 0))
    options = cli.parse_args()
    result = (
        replay_r9(options.r9)
        if options.r9
        else analyze(
            options.log.read_text(encoding="utf-8-sig"),
            entry_armed=options.entry_armed,
            image_base=options.base,
            ke_set_event=options.ke_set_event,
        )
    )
    print(json.dumps(result, indent=2))
