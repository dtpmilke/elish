"""Single-frame and cross-frame local regression checks for r11 KD correlation."""
from pathlib import Path
import unittest

from kd_chain import analyze

OWNER = "a"*32
COMMON = "adapter=f arg=10 ctx=44 fence=33 node=0 engine=0 src=0 flags=2 thread=3"
FRAME = "frame=20 thread=8 owner="+OWNER
IRQ = "frame=50 thread=9 owner="+OWNER
NOTIFY = 0xffff000000000abc
LOG = "\n".join((
    "4: kd> R11-SUBMIT "+COMMON,
    "R11-DISPATCH "+COMMON+" sent=33",
    "R11-SUBMIT_RET "+COMMON+" status=0",
    f"R11-FENCE_NOTIFY_A adapter=f device=90 type=1 fence=33 node=0 engine=0 dest={NOTIFY:x}",
    "R11-FLIP_PLANE adapter=f arg=51 source=0 layer=1 present=100000034 index=0 flags=1 "+FRAME,
    "R11-FLIP_CONTEXT adapter=f arg=51 layer=1 present=100000034 context=44 allocation=55 "+FRAME,
    "R11-FLIP_ROUTE display=60 source=0 target=6 "+FRAME,
    "R11-FLIP_RETURN adapter=f arg=51 status=0 "+FRAME,
    "R11-FLIP_NOTIFY_ITEM adapter=f target=6 index=0 layer=1 present=100000034 "+IRQ,
    f"R11-FLIP_NOTIFY_CALL adapter=f device=90 callback={NOTIFY:x} kind=a target=6 count=1 "+IRQ,
    "R11-FLIP_NOTIFY_RETURN adapter=f kind=a "+IRQ,
))
ETW = [(1,26,{"pDxgAdapter":["43"],"pMiniportContext":["15"]}),
       (3,178,{"hContext":["444"],"SubmitSequence":["412"],"bPresent":["1"]}),
       (4,386,{"pDxgAdapter":["43"],"FlipSubmitSequence":["412"],"FlipDoNotFlip":["0"],
               "VidPnSourceId":["0"],"LayerIndex":["1"],"PresentId":["0x100000034"],"PlaneCount":["1"]})]


class Correlate(unittest.TestCase):
    def report(self, log=LOG, records=ETW):
        return analyze(log,NOTIFY,OWNER,records,412)

    def test_one_plane(self):
        r = self.report()
        self.assertEqual(r["private_submissions"][0]["status"],"completion_callback")
        self.assertEqual(r["display_planes"][0]["status"],"notify_returned")
        self.assertEqual(r["etw_to_display"][0]["sequence"],"0x19c")
        self.assertEqual(r["private_submit_to_display"],"unresolved_no_shared_per_frame_id")

    def test_neighbor_notification(self):
        for change in ("target=7 index=0 layer=1 present=100000034","target=6 index=0 layer=0 present=100000034",
                       "target=6 index=0 layer=1 present=34","target=6 index=0 layer=1 present=100000035"):
            with self.subTest(change=change):
                r = self.report(LOG.replace("target=6 index=0 layer=1 present=100000034",change))
                self.assertEqual(r["display_planes"][0]["status"],"notify_unobserved")

    def test_wrong_engine_and_callback(self):
        r = self.report(LOG.replace("node=0 engine=0 dest=","node=0 engine=1 dest=")
                        .replace(f"callback={NOTIFY:x}","callback=abc"))
        self.assertEqual(r["private_submissions"][0]["status"],"completion_unresolved")
        self.assertEqual(r["display_planes"][0]["status"],"notify_unobserved")

    def test_wrong_topology_or_context(self):
        for log in (LOG.replace("FLIP_ROUTE display=60 source=0","FLIP_ROUTE display=60 source=2"),
                    LOG.replace("FLIP_ROUTE display=60 source=0 target=6 frame=20","FLIP_ROUTE display=60 source=0 target=6 frame=21")):
            self.assertNotEqual(self.report(log)["display_planes"][0]["status"],"notify_returned")

    def test_ambiguous_sequence_or_miniport(self):
        for records in ([*ETW,ETW[1]],ETW[1:],[*ETW,(9,26,{"pDxgAdapter":["43"],"pMiniportContext":["16"]})]):
            self.assertFalse(self.report(records=records)["etw_to_display"])

    def test_neighbor_etw_or_reused_ids(self):
        for key,value in (("FlipSubmitSequence","413"),("PresentId","0x34"),("LayerIndex","0"),("FlipDoNotFlip","1")):
            d = {**ETW[2][2],key:[value]}
            self.assertFalse(self.report(records=[*ETW[:2],(4,386,d)])["etw_to_display"])
        r = self.report(LOG+"\n"+LOG.splitlines()[4])
        self.assertEqual(r["display_planes"][0]["status"],"ambiguous_present_reuse")
        self.assertFalse(r["etw_to_display"])

    def test_unreadable_submit_or_retired_adapter(self):
        for extra in ((9,178,{}), (9,25,{"pDxgAdapter":["43"]})):
            self.assertFalse(self.report(records=[*ETW,extra])["etw_to_display"])

    def test_both_fence_sites_and_reuse(self):
        self.assertEqual(self.report(LOG.replace("FENCE_NOTIFY_A","FENCE_NOTIFY_B"))["private_submissions"][0]["status"],
                         "completion_callback")
        r = self.report(LOG+"\n"+LOG.splitlines()[0])
        self.assertEqual(r["private_submissions"][0]["status"],"ambiguous_fence_reuse")

    def test_r10_has_no_qualifying_markers(self):
        path = Path(__file__).resolve().parents[1]/"hfi1r10/live/capture/trace.log"
        r = self.report(path.read_text(encoding="utf-8"))
        self.assertEqual((r["private_submissions"],r["display_planes"],r["etw_to_display"]),([],[],[]))


if __name__ == "__main__":
    unittest.main()
