import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from queue_report import NS, PROVIDER, analyze_rows, read_events


def dma(t, eid, seq, fence, ctx=4, preempted=False):
    fields = dict(hContext=ctx, ulQueueSubmitSequence=seq, PacketType=0)
    if eid == 175:
        fields.update(uliSubmissionId=fence)
    else:
        fields.update(uliCompletionId=fence,bPreempted=preempted)
    return (t,t,eid,10,fields)


def timeout(t):
    return (t,t,540,4,dict(pDxgAdapter=123,NodeOrdinal=0,EngineOrdinal=1,
                             LastHwCompletedFenceId=10,LastHwSubmittedFenceId=13))


class QueueBoundary(unittest.TestCase):
    def test_select_first_timeout_on_requested_engine(self):
        second = timeout(6)
        second[4]["EngineOrdinal"] = 0
        report = analyze_rows([timeout(3), second], 0, engine=0)
        self.assertEqual(report["selected_event_row"], 6)
        self.assertEqual(report["engine_timeout"]["engine"], 0)
        self.assertIsNone(analyze_rows([timeout(3)], 0, engine=0)["selected_event_row"])

    def test_isolated_offset_change_in_tracerpt(self):
        with TemporaryDirectory() as d:
            xml = Path(d)/"trace.xml"
            clocks = ["13:00:00.000000000+03:59", "13:00:00.008000000+04:00", "13:00:00.016000000+03:59"]
            xml.write_text("<Events>"+"".join(
                f'<Event xmlns="{NS[1:-1]}"><System><Provider Guid="{PROVIDER}"/><EventID>540</EventID>'
                f'<TimeCreated SystemTime="2026-11-19T{c}"/></System></Event>' for c in clocks)+"</Events>")
            info = {}
            times = [t for t,*_ in read_events(xml,clock_info=info)]
            self.assertEqual(info["timebase"],"relative_to_first_offset")
            self.assertEqual([b-a for a,b in zip(times,times[1:])],[8000000,8000000])

    def test_before_probe_with_late_completion_and_preemption(self):
        report=analyze_rows([dma(1,175,1,10),dma(2,176,1,10),dma(3,175,2,11),
                             dma(4,175,3,12),timeout(5),dma(6,176,2,11),dma(7,176,3,12,preempted=True)],0)
        group,=report["observed_contexts"]
        self.assertEqual(group["last_completed"]["seq"],1)
        self.assertEqual(group["first_outstanding"]["seq"],2)
        candidates=report["engine_timeout"]["outstanding_fence_matches"]
        self.assertEqual([(p["fence"],p["disposition"]) for p in candidates],[(11,"completed"),(12,"preempted")])

    def test_context_reuse_wrong_node_and_overlapping_submit(self):
        rows=[(1,1,27,0,{"hDevice":9,"pDxgAdapter":123}),
              (2,2,30,0,{"hContext":4,"hDevice":9,"NodeOrdinal":0}),dma(3,175,2,11),
              (4,4,31,0,{"hContext":4}), (5,5,30,0,{"hContext":4,"hDevice":9,"NodeOrdinal":1}),
              dma(6,175,2,11),dma(7,175,3,12,ctx=8),dma(8,175,3,12,ctx=8),timeout(9)]
        report=analyze_rows(rows,0)
        self.assertFalse(report["engine_timeout"]["outstanding_fence_matches"])
        self.assertEqual(report["anomalies"]["overlapping_identical_keys"],1)

    def test_no_submits_loss_and_time_ties(self):
        self.assertEqual(analyze_rows([],0)["coverage"],"trace_has_no_scheduler_submissions")
        x=analyze_rows([dma(3,175,2,11),dma(5,176,2,11),timeout(5)],3)
        self.assertEqual(x["coverage"],"loss_or_loss_unknown")
        self.assertTrue(x["rows_tied_with_boundary"])
        self.assertFalse(x["engine_timeout"]["outstanding_fence_matches"])

    def test_vsync_no_engine_and_trace_tail(self):
        rows=[dma(1,175,1,10),(2,2,541,4,{"PresentId":17})]
        self.assertNotIn("engine_timeout",analyze_rows(rows,0))
        self.assertEqual(analyze_rows(rows[:1],0)["boundary"],"end_of_trace_no_observed_tdr")

    def test_vsync_scopes_adapter_and_time(self):
        def sample(t, adapter, target, frame):
            return (t,t,17,4,dict(pDxgAdapter=adapter,VidPnSourceId=0,VidPnTargetId=target,
                                   FrameNumber=frame,FrameQPCTime=t*8))
        rows = [sample(1,123,3,1), dma(2,175,2,11), sample(3,321,3,2),
                sample(4,123,0,99),sample(5,123,0,101),timeout(6),sample(7,123,3,2)]
        output, idle = analyze_rows(rows,0)["vsync_during_timeout_window"]["outputs"]
        self.assertEqual((output["target"],output["distinct_frames"],output["largest_gap_ticks"]),(0,2,8))
        self.assertFalse(output["consecutive_frame_numbers"])
        self.assertEqual((idle["target"],idle["records"]),(3,0))
