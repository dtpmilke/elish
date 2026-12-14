"""Offline orchestration regression with archived KD response envelopes."""
import re
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import observe
from plan import GATE, Point, image, rows


R9 = Path(__file__).resolve().parents[1] / 'hfi1r9/live'
OWNER = '1' * 32
BASE = observe.load(R9/'identity.json')['base']
THREAD = 0xffff9402f1436080
STACK = 0xfffff2099c807db0
CTX = 0xffff9402f917c000
OBJ = 0xffff9402f9a8e730
CPU = 0xffff800000001000  # synthetic gate sample
SETTER = 0xffff800000002000


def receipt(filename):
    rec = observe.load(R9/filename)
    return observe.check_receipt(rec, rec['ExitCode'], 1, resume=rec['Mode']=='Stay' and rec['ExitCode']==3)


class ReplaySession:
    """Model state changes only in memory. No KD directory or runner is opened."""
    def __init__(self, out):
        self.out = out
        self.pin = (1,8216,639306629111074970,12476)
        self.held = True
        self.breakpoints = {}
        self.commands = []
        self.go_count = 0
        self.wrong_module = False
        self.wrong_fix = False
        self.foreign_on_failure = False
        self.fail_id = None
        self.pe = image()
        self.row_template = receipt('dsi-armed-87e6477a.json')['Output'].splitlines()[0]
        self.wait_line = (f'7: kd> R10-WAIT_RETURN job=1 handle=10101 result=80c left=2 '
                          f'thread={THREAD:x} cpu={CPU:x} sp={STACK:x} owner={OWNER}')

    def state(self):
        return {'State': 'break' if self.held else 'running'}

    def interrupt(self):
        self.held = True

    def since(self,cursor):
        return {1:f'7: kd> R10-GATE-{OWNER}\n', 2:self.wait_line+'\n'}[cursor]

    def listing(self):
        if not self.breakpoints:
            return receipt('dsi-before-0403dee5.json')['Output']
        result = []
        for ident,(address,body) in sorted(self.breakpoints.items()):
            # Use the actual r9 listing's whitespace, address separator, pass count,
            # state columns, module symbol style and escaped breakpoint commands.
            addr = f'{address:016x}'
            prefix = self.row_template.split('"')[0]
            prefix = re.sub(r'(?<=kd> )\s*21 e', f'    {ident} e', prefix)
            prefix = prefix.replace('fffff802`295e0c14', addr[:8]+'`'+addr[8:])
            prefix = prefix.replace('0x100c14',hex(address-BASE))
            result.append((prefix if not result else prefix.split('kd> ')[1])+'"'+body+'"')
        return '\n'.join(result)

    def send(self,command):
        if not self.held:
            raise AssertionError(f'command while running: {command}')
        self.commands.append(command)
        if command=='r pc':
            return receipt('entry-9d23b363.json')
        if command=='lmvm qcdxkm8250':
            mod=receipt('module-21c412fd.json')
            if not self.wrong_module:
                # Preserve real legacy receipts for the rejection test. For the
                # simulated r10 boot derive the checksum from the signed fixture.
                mod['Output']=mod['Output'].replace('002C91B4',f'{self.pe.OPTIONAL_HEADER.CheckSum:08X}')
            return mod
        output=''
        if command=='bl':
            output=self.listing()
        elif command.startswith('bp'):
            match=re.fullmatch(r'bp(\d+) 0x([0-9a-f]+) "(.+)"',command)
            ident=int(match[1])
            if ident==self.fail_id:
                if self.foreign_on_failure:
                    self.breakpoints[ident]=(int(match[2],16),'.echo foreign')
                raise RuntimeError('injected install failure')
            self.breakpoints[ident]=(int(match[2],16),match[3])
        elif command.startswith('bc '):
            del self.breakpoints[int(command[3:])]
        elif command=='g':
            self.go_count+=1
            self.held=self.go_count==1  # synthetic target hits gate on first resume
            rec=receipt('dsi-resume-13adb36d.json')
            rec['LogPos']=self.go_count
            return rec
        elif 'R10VAL ' in command:
            if '@pc' in command:
                values=(BASE+GATE,8,0,0,0x10100,0x10101,THREAD,CPU,STACK)
            elif 'nt!KeSetEvent' in command:
                self.assert_in_command(command,CTX+0xb58)
                values=(OBJ,SETTER,SETTER)
            else:
                self.assert_in_command(command,BASE+0x21e388)
                values=(CTX,)
            output='7: kd> R10VAL '+' '.join(f'{v:016x}' for v in values)
        elif 'R10CODE ' in command or 'R10FIX ' in command:
            addrs=re.findall(r'dwo\(0x([a-f0-9]+)\)',command)
            values=[int.from_bytes(self.pe.get_data(int(a,16)-BASE,4),'little') for a in addrs]
            marker='R10FIX' if 'R10FIX ' in command else 'R10CODE'
            if marker=='R10FIX' and self.wrong_fix:
                values[0]=0x51000400  # the actual r9 SUB
            output=f'7: kd> {marker} '+' '.join(f'{v:08x}' for v in values)
        else:
            raise AssertionError(command)
        return {'Output':output}

    @staticmethod
    def assert_in_command(command,address):
        assert f'poi(0x{address:x})' in command, command


class ObserveReplayTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.s=ReplaySession(Path(self.temp.name))

    def replay(self):
        with patch.object(observe.time,'sleep'):
            observe.observe(self.s,OWNER,gate_seconds=.1,trace_seconds=.1)

    def test_first_gate_verified_and_all_probes_removed_before_resume(self):
        self.replay()
        gates,points=observe.make_points(BASE,OWNER)
        installs=[c for c in self.s.commands if c.startswith('bp')]
        self.assertEqual(installs,[gates.install()]+[p.install() for p in points])
        self.assertEqual(self.s.go_count,3)
        self.assertFalse(self.s.held)
        self.assertEqual(self.s.breakpoints,{})
        self.assertEqual(self.s.commands[-2:],['bl','g'])
        self.assertEqual(observe.load(self.s.out/'session.json')['entry_armed'],True)
        raw=(self.s.out/'trace.log').read_text()
        self.assertIn(f'obj={OBJ:x}',raw)
        self.assertIn(self.s.wait_line,raw)

    def test_real_bl_row_matches_r9_probe(self):
        listing=receipt('dsi-armed-87e6477a.json')['Output']
        body='.printf "D91e5ece-ENABLE port=%x raw=%x classes=%x", @w20,@w11,@w13; .echo; gc'
        self.assertTrue(Point(21,BASE+0x100c14,body).matches(listing))
        self.assertEqual(len(rows(listing)),9)

    def test_partial_install_fails_closed(self):
        self.s.fail_id=3
        with self.assertRaisesRegex(RuntimeError,'injected install failure'):
            self.replay()
        self.assertEqual(self.s.breakpoints,{})
        self.assertTrue(self.s.held)
        self.assertEqual(self.s.go_count,1)
        self.assertFalse((self.s.out/'session.json').exists())

    def test_partial_install_never_removes_foreign_replacement(self):
        self.s.fail_id=3
        self.s.foreign_on_failure=True
        with self.assertRaisesRegex(RuntimeError,'unconfirmed cleanup'):
            self.replay()
        self.assertEqual(set(self.s.breakpoints),{3})
        self.assertEqual(self.s.breakpoints[3][1],'.echo foreign')
        self.assertTrue(self.s.held)
        self.assertNotIn('bc 3',self.s.commands)

    def test_wrong_module_rejected_before_arm(self):
        self.s.wrong_module=True
        with self.assertRaisesRegex(ValueError,'signed module entry'):
            self.replay()
        self.assertEqual(self.s.commands,['r pc','lmvm qcdxkm8250'])

    def test_stale_retry_code_rejected_before_first_resume(self):
        self.s.wrong_fix=True
        with self.assertRaisesRegex(ValueError,'r10 retry guard'):
            self.replay()
        self.assertEqual(self.s.go_count,0)
        self.assertEqual(self.s.breakpoints,{})

    def test_actual_timeout_and_wrong_ack_are_rejected(self):
        raw=observe.load(R9/'checksum-0abce9f7.json')
        with self.assertRaises(RuntimeError):
            observe.check_receipt(raw,raw['ExitCode'],1)
        wrong=observe.load(R9/'entry-9d23b363.json')
        wrong['Ack']='__KD_ACK_unrelated_END__'
        with self.assertRaises(RuntimeError):
            observe.check_receipt(wrong,0,1)


if __name__=='__main__':
    unittest.main()
