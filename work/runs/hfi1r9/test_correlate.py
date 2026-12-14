"""Synthetic observer cases and an independent unmodified r8 archive replay."""
import unittest

from correlate import ao_relation, correlate, replay_r8
from firmware_journal import RECORD, decode


HDR=0x1020041e
IDX=(368<<16)|364
HOST=dict(kind='host_publication', epoch='synthetic-boot-1', owner='a'*32,
          header=HDR,sequence=0x102, rd=364,wr=368,size=1024,packet_index=364,length_dwords=4,
          clock_domain='gmu_ao32',ticks=0xfffffff9,position='after_wr_before_doorbell',
          doorbell_issued=None,source='synthetic')
GOOD=[(1,1),(7,364),(9,368),(2,IDX),(3,4),(5,HDR),(4,368)]


def fixture(events, *, prune=(), host=None, first=1021, start_tick=0xfffffffa):
    raw=bytearray(0x4000)
    for i,(tag,value) in enumerate(events):
        RECORD.pack_into(raw,16*((first+i)%1024),0x21,(start_tick+i)&0xffffffff,0x52390000|tag,value)
    journal=decode(bytes(raw),profile='r9')
    window=dict(epoch=HOST['epoch'],journal_sha256=journal['sha256'],oldest_slot=first,count=len(events),
                order_source='synthetic producer head and retained count',identity_source='synthetic matching generation',
                no_reuse_source='synthetic unique publication and slot lifetime',ao_source='synthetic same counter epoch',
                ao_max_separation_ticks=1024,irq_precedes_drain_source='synthetic IRQ marker before LDRD',post_store_source='synthetic tag issued after store',
                target_pending_through_window_source='synthetic continuous pending evidence')
    for key in prune:
        del window[key]
    return correlate(HOST if host is None else host,journal,window=window)


class CorrelateTest(unittest.TestCase):
    def test_archive_is_separate_from_synthetic(self):
        data=replay_r8()
        self.assertEqual(data['evidence_class'],'archived_r8')
        self.assertIsNone(data['result']['doorbell_issued'])
        self.assertEqual(data['result']['available_measurements'],['rx'])
        self.assertEqual(data['result']['exact_header_slots'],[])
        self.assertEqual(data['result']['attempts'],[])

    def test_positive_header_store_wraps_slots_and_timer(self):
        out=fixture(GOOD)
        self.assertEqual(out['association'],'full_header_and_post_store')
        poll,=out['attempts']
        self.assertEqual(poll['registers']['call'],'first')
        self.assertEqual((poll['preceding_irq_slot'],poll['indices_slot'],poll['fields'][-1]['slot']),(1021,0,3))
        self.assertEqual(out['irq_markers_logged_after_publication'],[1021])
        self.assertEqual(out['irq_caused_by_target_doorbell'],'undetermined')

    def test_prologue_samples_payload_not_logger_clock(self):
        # Host tick fffffff9. Both logger records occur later, after wrap.
        for value,relation in ((0xfffffff8,'unknown'), (0xfffffff9,'unknown'), (0,'after_publication')):
            out=fixture([(10,value),*GOOD],start_tick=1,first=1023)
            sample,=out['irq_prologue_samples']
            self.assertEqual((sample['slot'],sample['info_slot'],sample['info']), (1023,0,1))
            self.assertEqual((sample['prologue_ao'],sample['logger_tick'],sample['temporal_relation']),
                             (value,1,relation))
            self.assertEqual(out['attempts'][0]['prologue_slot'],1023)
            self.assertEqual(out['hardware_irq_trigger_time'],'unobserved')
        out=fixture([(10,0),*GOOD],prune=['ao_source'],start_tick=1)
        self.assertEqual(out['irq_prologue_samples'][0]['temporal_relation'],'unknown')

    def test_prologue_needs_adjacent_observer_info_and_known_epoch(self):
        for events in ([(10,0xfffffffa)],[(1,1),(10,0xfffffffa)],
                       [(10,0xfffffffa),(7,364),(1,1)],[(10,0xfffffffa),(10,0xfffffffa),(1,1)]):
            samples=fixture(events)['irq_prologue_samples']
            self.assertTrue(samples)
            self.assertTrue(all(s['temporal_relation']=='unknown' and s['info_slot'] is None for s in samples))
        missing=fixture([(10,0xfffffffa),*GOOD],prune=['order_source'])
        self.assertEqual(missing['irq_prologue_samples'],[])
        with self.assertRaisesRegex(ValueError,'epoch'):
            fixture([(10,0xfffffffa),*GOOD],host=dict(HOST,epoch='other epoch'))

    def test_prologue_future_sample_conflicts_with_log_order(self):
        sample,=fixture([(10,100),*GOOD],start_tick=1)['irq_prologue_samples']
        self.assertEqual(sample['pairing'],'inconsistent_firmware_clock_order')
        self.assertEqual(sample['temporal_relation'],'unknown')

    def test_no_timestamp_comparison_across_domains(self):
        host=dict(HOST,clock_domain='host_utc')
        self.assertEqual(fixture(GOOD,host=host)['irq_markers_logged_after_publication'],[])
        self.assertEqual(fixture(GOOD,prune=['ao_source'])['irq_markers_logged_after_publication'],[])
        self.assertEqual(ao_relation(7,7,256),'unknown')
        self.assertEqual(ao_relation(6,7,256),'unknown')
        self.assertEqual(ao_relation(300,7,256),'unknown')
        self.assertEqual(ao_relation(0,0xffffffff,2**31),'unknown')

    def test_missing_order_or_identity_does_not_promote_header(self):
        for key in ('identity_source','order_source','no_reuse_source'):
            result=fixture(GOOD,prune=[key])
            self.assertEqual(result['association'],'unresolved_order_or_identity')
            self.assertEqual(len(result['exact_header_slots']),1)

    def test_missing_or_truncated_full_registers(self):
        for events in (GOOD[:1]+GOOD[3:], [GOOD[0],(7,0x10000+364),*GOOD[2:]],
                       [GOOD[0],GOOD[1],(9,0x10000+368),*GOOD[3:]]):
            self.assertEqual(fixture(events)['association'],'indices_without_matching_full_registers')

    def test_repeat_poll_under_same_irq(self):
        empty=[(1,1),(7,364),(9,364),(2,(364<<16)|364)]
        out=fixture(empty+[(8,364),*GOOD[2:]])
        self.assertEqual(out['association'],'full_header_and_post_store')
        self.assertEqual(out['attempts'][-1]['registers']['call'],'repeat')
        self.assertEqual(len({row['preceding_irq_slot'] for row in out['attempts']}),1)

    def test_postpublication_empty_requires_separate_pending_evidence(self):
        empty=[(1,1),(7,364),(9,364),(2,(364<<16)|364)]
        def classify(**kw):
            return fixture(empty,**kw)['association']
        self.assertIn('sampled_empty',classify())
        self.assertNotIn('sampled_empty',classify(prune=['target_pending_through_window_source']))
        self.assertNotIn('sampled_empty',classify(start_tick=0xfffff000))
        self.assertNotIn('sampled_empty',classify(start_tick=HOST['ticks']))
        self.assertNotIn('sampled_empty',classify(prune=['irq_precedes_drain_source']))

    def test_length_zero_discard_is_not_a_copied_header(self):
        out=fixture(GOOD[:4]+[(3,0),(6,368)])
        self.assertEqual(out['association'],'published_slot_zero_length_and_discard_to_write')
        self.assertEqual(out['exact_header_slots'],[])

    def test_no_positive_on_duplicate_header_or_out_of_order_store(self):
        self.assertEqual(fixture(GOOD+GOOD)['association'],'ambiguous_target_header')
        self.assertEqual(fixture(GOOD[:5]+[GOOD[6],GOOD[5]])['association'],'ambiguous_marker_sequence')

    def test_epoch_mismatch_raises(self):
        with self.assertRaisesRegex(ValueError,'epoch'):
            fixture(GOOD,host=dict(HOST,epoch='other generation'))
