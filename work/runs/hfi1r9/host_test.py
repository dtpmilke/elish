"""Unit checks against the r8 packet values; AO values in these tests are invented."""
import json
import os
from pathlib import Path
import subprocess
import unittest

from host_publication import HostPlan, ROOT

R8 = ROOT/'work/runs/hfi1r8'


class HostTests(unittest.TestCase):
    def setUp(self):
        pins=json.loads((R8/'runtime.json').read_text())
        self.p=HostPlan(pins['module_base'],'ab'*16)
        q=json.loads((R8/'queue-snapshot.json').read_text())['queues'][0]
        self.row=(f'[HFI-PUB:{self.p.owner}] pc={self.p.address:016x} '
                  f'hdr={int(q["first_pending_words"][0],16):08x} rd={q["read"]:x} wr={q["write"]:x} '
                  f'cap=400 old={q["read"]:x} len=4 pad=0 ao=01234567')

    def test_decode_and_wrap(self):
        record,=self.p.decode('>>> bp20 "'+self.row+'"\n2: kd> '+self.row,'boot2')
        self.assertEqual((record['sequence'],record['packet_index'],record['wr']),(0x102,364,368))
        wrapped,=self.p.decode(self.row.replace('wr=170','wr=2').replace('old=16c','old=3fe'),'boot2')
        self.assertEqual(wrapped['wr'],2)
        self.assertIsNone(record['doorbell_issued'])

    def test_inconsistent_or_partial_evidence(self):
        for row in (self.row[:-3],self.row.replace('cap=400','cap=800'),self.row.replace('len=4','len=1'),
                    self.row.replace('old=16c','old=1'),self.row.replace('hdr=1020041e','hdr=1020041d')):
            with self.assertRaises(ValueError):
                self.p.decode(row,'same')
        self.assertEqual(self.p.decode('>>> .echo '+self.row,'same'),[])

    def test_validate_real_kd_command(self):
        cmd=self.p.install('4: kd>')
        env=dict(os.environ,HFI_HOST_CMD=cmd,HFI_HOST_LIB=str(ROOT/'tools/kd-v3/kdv3-lib.ps1'))
        script='. $env:HFI_HOST_LIB; Test-KdCommandLine -Line $env:HFI_HOST_CMD -Normalize | ConvertTo-Json -Compress'
        result=subprocess.run(['powershell.exe','-NoProfile','-NonInteractive','-ExecutionPolicy','Bypass',
                                '-Command',script],capture_output=True,env=env,timeout=12,check=True)
        checked=json.loads(result.stdout)
        self.assertTrue(checked['Ok'],checked)
        self.assertEqual(checked['Command'],cmd)

    def test_clear_ownership(self):
        addr=f'{self.p.address:016x}'
        listing=f' 20 e Disable Clear  {addr[:8]}`{addr[8:]}    0001 (0001) qcdxkm8250+0x2bebc8 "{self.p.body}"'
        self.assertEqual(self.p.clear(listing),'bc 20')
        with self.assertRaises(ValueError):
            self.p.install(listing)
        with self.assertRaises(ValueError):
            self.p.clear(listing.replace(self.p.owner,'c'*32))

class HeadTests(unittest.TestCase):
    def setUp(self):
        from host_head import HeadPlan
        capture=R8/'capture'
        self.plan=HeadPlan(json.loads((capture/'anchor.json').read_text()),(capture/'hfi1-H.bin').read_bytes())

    def sample(self,phase,slot,lo):
        p=self.plan
        m=p.marker(phase)
        return (f'>>> .echo {m} raw=00000000\n5: kd> {m} start=00000002,{lo:08x},00000002\n'
                f'{m} raw={slot:08x} h=ffffdb8b12345000 mmio={p.mmio:016x} ring={p.ring:016x} '
                f'thread={p.anchor["thread"]:016x}\n{m} end=00000002,{lo+1:08x},00000002')

    def test_bracket(self):
        p=self.plan
        before=p.parse(self.sample('before',0x10042,0x10),'before')
        for slot,expected in ((0x42,0x42),(0x43,None)):
            bracket=p.compare(before,p.parse(self.sample('after',slot,0x13),'after'))
            self.assertEqual(bracket['next_slot'],expected)
            self.assertEqual(bracket['ao64_samples'],[0x200000010,0x200000011,0x200000013,0x200000014])

    def test_bad_reads_or_epoch(self):
        p=self.plan
        line=self.sample('before',0x42,0x10)
        for malformed in (line.replace('start=00000002','start=00000003'),
                          line.replace('raw=00000042','raw=0000ffff'),
                          line.replace(f'mmio={p.mmio:016x}','mmio=0000000000000000')):
            with self.assertRaises(ValueError):p.parse(malformed,'before')
        before=p.parse(line,'before')
        with self.assertRaises(ValueError):
            p.compare(before,p.parse(self.sample('after',0x42,2),'after'))

    def test_head_command_accepted_by_real_offline_kd_validator(self):
        cmd=self.plan.command('before')
        env=dict(os.environ,HFI_HOST_CMD=cmd,HFI_HOST_LIB=str(ROOT/'tools/kd-v3/kdv3-lib.ps1'))
        script='. $env:HFI_HOST_LIB; Test-KdCommandLine -Line $env:HFI_HOST_CMD -Normalize | ConvertTo-Json -Compress'
        result=subprocess.run(['powershell.exe','-NoProfile','-NonInteractive','-ExecutionPolicy','Bypass',
                                '-Command',script],capture_output=True,env=env,timeout=12,check=True)
        checked=json.loads(result.stdout)
        self.assertTrue(checked['Ok'],checked)
        self.assertEqual(checked['Command'],cmd)
