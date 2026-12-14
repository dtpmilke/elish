"""Replay the last inspect and clear of HFI1r3 without a debugger."""
import re
import json
import shutil
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch
from uuid import UUID

from host_adapter import Pins, RealKdAdapter, model

RUN = Path(__file__).resolve().parents[3] / 'runs/hfi1r3'

def load(path):
    return json.loads(path.read_text(encoding='utf-8-sig'))

class CleanupReplay(unittest.TestCase):
    def replay(self, bad_ack=False, changed_post=False, r4=False, late=False):
        run = RUN.with_name('hfi1r4') if r4 else RUN
        record = load(run/'ownership.json')
        raw_log = (run/'kd-before-return.log').read_bytes()
        if r4:
            inspect_nonce = 'e81b2c300cbb48418744a9d9bfbb0818'
            clear_nonce = '134d6291fb9a4835a57786c157781eee'
            inspect = load(run/'control'/f'{inspect_nonce}-confirmed.json')
            clear_start = load(run/'control'/f'{clear_nonce}-pending.json')['started']
            start = raw_log.index(f'>>> !hfi_bridge.hfi clear req={clear_nonce}'.encode())
            output = raw_log[start:]
            bridge = json.loads(re.search(rb'^.*?HFI_BRIDGE_JSON:(\{.*\})\r?$', output, re.M)[1])
            ack = re.search(rb'^0: kd> (__KD_ACK_([0-9a-f]{32})_END__)\r?\n', output, re.M)
            generation, _, creation = inspect['sender']['LogPosEnd'].split(':')
            # The r4 sender envelope and post-probe were never archived.
            sender = dict(inspect['sender'], RequestId=ack[2].decode(), Ack=ack[1].decode(),
                          LogPos=f'{generation}:{start}:{creation}',
                          LogPosEnd=f'{generation}:{start+ack.end()}:{creation}')
            steps = [inspect, dict(bridge=bridge, sender=sender)]
        else:
            steps = [load(run/'control'/f'{nonce}-confirmed.json') for nonce in (
                'e26ad76b7e344609b814b070d84cfd96','dd1b8261556147fb8e4f49e9686c7598')]
        identity = model.Identity(**record['identity'])
        first = steps[0]['bridge']['request_nonce']
        ctx = load(run/'control'/f'{first}-pending.json')['request']['context']
        context = model.Context(**dict(ctx, identity=identity))
        step = 0
        ticks = steps[0]['finished']-2
        sent = []
        def probe(*args, **kwargs):
            nonlocal step, ticks
            if r4 and step == 1:
                ticks += 0.8
            r = steps[step]['sender']
            return {'LogPos':r['LogPosEnd'], 'Status':{'EffectiveState':'break'}, 'Pending':False} if len(sent)>step else {'LogPos':r['LogPos'], 'Status':{'EffectiveState':'break'}, 'Pending':False}
        def send(command, timeout):
            nonlocal ticks
            data = steps[step]
            assert data['bridge']['request_nonce'] in command
            sent.append(data['bridge']['operation'])
            if r4 and step == 1:
                self.assertGreaterEqual(timeout, 1.4)
                self.assertLessEqual(timeout, 7 - 0.8 - 2 + 0.001)
                ticks += 5.5 if late else 1.4
            else:
                ticks = data['finished']
            sender = dict(data['sender'])
            if bad_ack and step==1: sender['Ack']='wrong'
            return sender
        def source():
            nonlocal step, ticks
            if sent==['inspect','clear']:
                raise RuntimeError('redundant process probe: cleanup budget exhausted')
            if r4 and len(sent) == 1:
                ticks = clear_start
            step=len(sent)
            return context
        with tempfile.TemporaryDirectory() as tmp:
            directory=Path(tmp)
            store=model.FileStore(directory/'ownership.json')
            shutil.copyfile(run/'ownership.json',store.path)
            pins=Pins(**load(run/'runtime.json'))
            with patch.object(RealKdAdapter,'_validate_files'):
                adapter=RealKdAdapter(pins,directory/'journal',execute=True,sender=SimpleNamespace(send=send),now=lambda:ticks,tick_ms=lambda:100)
            adapter.image_size=steps[0]['bridge']['facts']['image_size']
            adapter.identity=identity
            adapter._module_incarnation=identity.module_incarnation
            adapter._probe=probe
            adapter._raw_interval=lambda a,b:raw_log[int(a.split(':')[1]):int(b.split(':')[1])].decode()
            adapter._context_from=lambda p: None if changed_post and len(sent)==2 else context
            adapter.clock_source=record['clock_source']
            if r4:
                adapter.deadline = record['deadline']
                # Begin before final inspect, including outer context probes.
                ticks = clear_start - 6.2
                adapter.begin_cleanup()
                ticks = load(run/'control'/f'{inspect_nonce}-pending.json')['started']
            lifecycle=model.BreakpointLifecycle(store=store,transport=adapter,
                clock=model.EpochClock(lambda:adapter.clock_source,lambda:ticks),
                identity=identity,context=source,evidence=model.ENGINE_SIZE4_EVIDENCE)
            with patch.object(model,'uuid4',side_effect=[UUID(x['bridge']['request_nonce']) for x in steps]+[UUID(int=1)]):
                result=lifecycle.cleanup()
            if r4:
                self.assertTrue((adapter.journal/f'{clear_nonce}-sender.json').is_file(), result.reason)
            if not bad_ack and not changed_post and not late:self.assertEqual(result.status,'CLEARED',result.reason)
            self.assertEqual(sent,['inspect','clear'])
            return result.status,store.read()['state']

    def test_confirmed_clear_survives_exhausted_followup_probe(self):
        self.assertEqual(self.replay(),('CLEARED','cleared'))

    def test_invalid_ack_or_changed_post_context_holds(self):
        for kwargs in ({'bad_ack':True},{'changed_post':True}):
            self.assertEqual(self.replay(**kwargs),('HOLD','installed'))


    def test_r4_raw_clear_with_reserved_verification(self):
        self.assertEqual(self.replay(r4=True), ('CLEARED', 'cleared'))

    def test_r4_late_sender_remains_unconfirmed(self):
        self.assertEqual(self.replay(r4=True, late=True), ('HOLD', 'installed'))

