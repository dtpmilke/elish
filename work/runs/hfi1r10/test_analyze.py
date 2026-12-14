import unittest
from pathlib import Path

from analyze import TraceError, analyze, replay_r9

BASE = 0xFFFFF00000000000
SETTER = 0xFFFFF00001004000
OWNER = "abcd1234"
FRAME = "thread=123 cpu=91 sp=820"
PAIR = f"job=4200 port=0 index=0 mask=3 h0=20200 h1=20201 dsi0=1000 dsi1=3000 value=1 {FRAME}"
ARM = "port=1 handle=20201 classes=1 addr=3110 thread=123 cpu=91 sp=760"
IRQ = "thread=990 cpu=92 sp=700"
DPC = "thread=980 cpu=93 sp=600"
CALL = "thread=980 cpu=93 sp=500"
BASE_TRACE = [
    f"TARGET h0=20200 h1=20201 obj=900 {FRAME}",
    f"PAIR_BEGIN {PAIR}",
    f"PAIR_DONE {PAIR}",
    f"ARM_READ raw=2000001 {ARM}",
    f"ARM_DONE written=2000003 {ARM}",
    f"ARM_AFTER raw=2000002 {ARM}",
    f"ISR adapter=400 msg=0 {IRQ}",
    f"MDSS display=1 raw=20 {IRQ}",
    f"POLLREQ display=1 ctx=400 first=20201 second=20200 {IRQ}",
    f"IRQREAD port=1 raw=3 enables=1 reg=3110 {IRQ}",
    f"IRQACK port=1 classes=1 {IRQ}",
    f"QUEUE pending=2220 mask=8000 display=400 {IRQ}",
    f"DEQUEUE pending=2220 mask=8000 {DPC}",
    f"DPCDONE mask=8000 callback={BASE + 0x9F760:x} {DPC}",
    f"SELECT handle=20201 class=1 obj=900 {DPC}",
    f"SET obj=900 callee={SETTER:x} caller={BASE + 0x101164:x} {CALL}",
    f"SETRET obj=900 previous=0 caller={BASE + 0x101164:x} {CALL}",
    "WAIT_OBJECT handle=20201 class=1 obj=900 ms=48 thread=123 cpu=91 sp=740",
    f"WAIT_RETURN job=4200 handle=20201 result=0 left=2 {FRAME}",
]


def fixture(lines, armed=True):
    text = "\n".join("7: kd> R10-" + line + " owner=" + OWNER for line in lines)
    return analyze(text, entry_armed=armed, image_base=BASE, ke_set_event=SETTER)


class AnalyzeTests(unittest.TestCase):
    def test_other_worker_cannot_claim_first_entry_gated_launch(self):
        stream = list(BASE_TRACE)
        stream[0] = stream[0].replace("thread=123", "thread=124")
        self.assertEqual(fixture(stream)["launch"], "first_pair_not_bound_to_entry_gate")

    def test_model_full_route(self):
        result = fixture(BASE_TRACE)
        self.assertEqual(result["launch"], "first_since_entry")
        self.assertEqual(result["w1c"], "done_sampled_w1c_store_completed_debugger_bit_clear")
        self.assertEqual(result["target_source"], "gate_and_wait")
        self.assertEqual(result["irq"]["route"], "ordered_stages_with_matching_pending_and_target")
        self.assertEqual(len(result["irq"]["target_set_returns"]), 1)

    def test_actual_r9_windows(self):
        live = Path(__file__).resolve().parents[1] / "hfi1r9/live"
        data = replay_r9(live)
        arm, top = sorted(data.values(), key=lambda x: x["timeout_80c"])
        self.assertEqual((arm["timeout_80c"], top["timeout_80c"]), (46, 94))
        self.assertEqual(arm["arm_raw"], {"0x2000000": 46})
        self.assertEqual(arm["disarm_raw"], {"0x2000002": 46})
        self.assertEqual(arm["skip_trigger"], 46)
        self.assertTrue(all(v["launch"] == "not_observed" and v["consecutive"] for v in data.values()))

    def test_missing_load_provenance(self):
        self.assertEqual(fixture(BASE_TRACE, False)["launch"], "first_in_observation")

    def test_second_launch_not_used_to_complete_first(self):
        self.assertEqual(
            fixture(BASE_TRACE[:2] + BASE_TRACE[1:])["launch"], "first_pair_missing_post_store"
        )

    def test_store_is_not_proof_of_hardware_readback(self):
        x = fixture([r for r in BASE_TRACE if not r.startswith("ARM_AFTER")])
        self.assertEqual(x["w1c"], "done_sampled_w1c_store_completed")
        y = fixture([r.replace("ARM_AFTER raw=2000002", "ARM_AFTER raw=2000003") for r in BASE_TRACE])
        self.assertTrue(y["w1c"].endswith("bit_still_set"))

    def test_stale_or_remote_store(self):
        x = fixture(
            [r.replace("sp=760", "sp=500") if r.startswith("ARM_DONE") else r for r in BASE_TRACE]
        )
        self.assertEqual(x["w1c"], "prearm_done_seen_store_unresolved")

    def test_stale_wait_object(self):
        x = fixture(
            [r.replace("obj=900", "obj=910") if r.startswith("WAIT_OBJECT") else r for r in BASE_TRACE]
        )
        self.assertEqual(x["target_source"], "object_mismatch")
        self.assertFalse(x["irq"]["target_set_calls"])

    def test_set_before_wait_and_no_wait_uses_gate(self):
        x = fixture([r for r in BASE_TRACE if not r.startswith("WAIT_OBJECT")])
        self.assertEqual(x["target_source"], "gate_table")
        self.assertTrue(x["irq"]["target_set_calls"])

    def test_other_controller_route(self):
        x = fixture(
            [r.replace("first=20201 second=20200", "first=20200 second=20201") for r in BASE_TRACE]
        )
        self.assertEqual(x["irq"]["route"], "mdss_dsi1_polled_dsi0_fanout_unresolved")

    def test_fanout_from_peer(self):
        rows = [
            r.replace("first=20201 second=20200", "first=20200 second=20201")
            .replace("IRQREAD port=1", "IRQREAD port=0")
            .replace("reg=3110", "reg=1110")
            .replace("IRQACK port=1", "IRQACK port=0")
            for r in BASE_TRACE
        ]
        result = fixture(rows)["irq"]
        self.assertEqual(result["route"], "mdss_dsi1_peer_dsi0_ack_fanout_to_target")
        self.assertEqual(len(result["peer_fanout_lines"]), 1)
        self.assertFalse(result["linked_lines"])

    def test_late_set_before_next_arm(self):
        rows = BASE_TRACE[:15] + BASE_TRACE[17:] + BASE_TRACE[15:17]
        result = fixture(rows)
        self.assertFalse(result["irq"]["target_set_calls"])
        self.assertEqual(len(result["late_after_wait_return"]["target_set_calls"]), 1)
        self.assertTrue(result["late_after_wait_return"]["linked_lines"])
        after_next = rows[:-2] + [BASE_TRACE[3]] + rows[-2:]
        self.assertFalse(fixture(after_next)["late_after_wait_return"]["target_set_calls"])

    def test_events_between_store_probes_retained_separately(self):
        rows = BASE_TRACE[:2] + BASE_TRACE[6:17] + BASE_TRACE[2:6] + BASE_TRACE[17:]
        result = fixture(rows)
        self.assertFalse(result["irq"]["target_set_calls"])
        self.assertTrue(result["irq_including_unordered_trigger_interval"]["target_set_calls"])

    def test_dispatch_overlap(self):
        rows = BASE_TRACE.copy()
        rows.insert(12, rows[11].replace("thread=990", "thread=991"))
        self.assertFalse(fixture(rows)["irq"]["linked_lines"])

    def test_set_on_other_thread(self):
        rows = [r.replace("thread=980", "thread=123") if r.startswith("SET") else r for r in BASE_TRACE]
        self.assertFalse(fixture(rows)["irq"]["linked_lines"])

    def test_wrong_setter_and_other_recipient(self):
        for old, new in [(f"callee={SETTER:x}", "callee=b00"), ("SET obj=900", "SET obj=910")]:
            self.assertFalse(
                fixture([r.replace(old, new) for r in BASE_TRACE])["irq"]["target_set_calls"]
            )

    def test_set_return_must_match_frame(self):
        rows = [r.replace("sp=500", "sp=501") if r.startswith("SETRET") else r for r in BASE_TRACE]
        self.assertFalse(fixture(rows)["irq"]["target_set_returns"])

    def test_quoted_echo_not_a_hit(self):
        self.assertEqual(analyze('>>> bp1 addr ".printf \\"R10-PAIR_BEGIN job=11\\""')["counts"], {})
        with self.assertRaises(TraceError):
            analyze("R10-PAIR_BEGIN job=???")
        with self.assertRaises(TraceError):
            analyze("R10-X owner=a\nR10-Y owner=b")


if __name__ == "__main__":
    unittest.main()
