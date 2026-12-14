"""Replay generated r20 handlers in CDB on local synthetic ARM64 dumps."""
import json
import os
from pathlib import Path
import re
import shutil
import struct
import subprocess
import tempfile

from prepare import HERE, prepare
from replay_r19 import replay
from verify_trigger import fixture

SYSTEM, STACK, QCDX = 0x10000000, 0x30000000, 0x40000000
ENGINE, PAGE = 0x60010000, 0x60040000
ARCHIVE = HERE.parent / 'hfi1r19'


def dump(path, pc, registers, stack_words):
    fixture(path, (ARCHIVE / 'kd-03/event540.bin').read_bytes())
    data = bytearray(path.read_bytes())
    count, directory = struct.unpack_from('<II', data, 8)
    streams = {kind: (size, loc) for kind, size, loc in
               struct.iter_unpack('<III', data[directory:directory+count*12])}
    size, mem = streams[5]
    addresses = {va: offset for va, _, offset in
                 struct.iter_unpack('<QII', data[mem+4:mem+size])}
    _, exc = streams[6]
    ctx, = struct.unpack_from('<I', data, exc+164)
    struct.pack_into('<Q', data, exc+24, pc)
    struct.pack_into('<Q', data, ctx+264, pc)
    for register, value in registers.items():
        struct.pack_into('<Q', data, ctx+8+8*register, value)
    for offset, fmt, value in stack_words:
        struct.pack_into('<'+fmt, data, addresses[STACK]+offset, value)
    struct.pack_into('<III', data, addresses[PAGE], 17, 0, 17)
    path.write_bytes(data)


def verify():
    apps = Path(os.environ['ProgramFiles']) / 'WindowsApps'
    debugger = os.environ.get('R16_CDB', str(apps /
        'Microsoft.WinDbg_1.2610.1001.0_x64__8wekyb3d8bbwe/amd64/cdb.exe'))
    symbols = HERE.parents[2] / 'data/kd/sym'
    archive = replay(ARCHIVE)
    assert [item['completion_id'] for item in archive['late_os_only']] == [17, 18]
    assert not any(item['matches'] for item in archive['late_os_only'])
    assert archive['first_new_done_read']['fence'] == 19

    def check(case, script, pc, registers, slots, setup, expected, forbidden=None):
        image = temp / f'{case}.dmp'
        commands = temp / f'{case}.txt'
        dump(image, pc, registers, slots)
        script = (draft / script).read_text().rstrip()
        if not script.endswith('; gc'):
            raise ValueError('Unexpected handler terminator')
        commands.write_text(setup + '\n' + script[:-4] + '\nq\n', encoding='ascii')
        proc = subprocess.run([debugger, '-z', image, '-sins', '-y', symbols, '-cf', commands],
                              capture_output=True, timeout=45)
        output = proc.stdout.decode(errors='replace')
        if (proc.returncode or re.search(r'Syntax error|Bad register|Memory access error|Extra character', output, re.I)
                or not re.search(expected, output, re.M)
                or (forbidden and re.search(forbidden, output, re.M))):
            raise RuntimeError(case + '\n' + output[-4500:])
        cases.append(case)

    cases = []
    with tempfile.TemporaryDirectory(dir=HERE) as folder:
        temp = Path(folder)
        if 'R16_CDB' not in os.environ:
            # Running CDB directly under WindowsApps is denied on some hosts.
            installed = Path(debugger).parent
            for name in ('cdb.exe', 'dbgeng.dll', 'dbgcore.dll', 'dbghelp.dll', 'dbgmodel.dll', 'symsrv.dll'):
                shutil.copyfile(installed / name, temp / name)
            debugger = temp / 'cdb.exe'
        draft = temp / 'preset'
        prepare(draft)
        initial = temp / 'first540.dmp'
        first_payload = (ARCHIVE / 'kd-03/event540.bin').read_bytes()
        fixture(initial, first_payload)
        commands = temp / 'first540.txt'
        script = (draft / 'on-event.kd').read_text().strip()
        # Minidumps cannot install breakpoints. Preserve their position in the
        # real handler and check both commands before substituting receipt markers.
        for num, site, filename in ((25, '0x11678', 'on-177.kd'),
                                    (28, '0x4a7f0', 'on-sched-notify.kd')):
            expected = f'bp{num} dxgmms2+{site} "$$><{(draft / filename).as_posix()}"'
            if script.count(expected) != 1:
                raise ValueError(f'Missing exact breakpoint command: {expected}')
            script = script.replace(expected, f'.echo R20_TEST_BP{num}')
        script = (script.replace('bc 22', '.echo R20_TEST_BC22')
                  .replace('bc 23', '.echo R20_TEST_BC23')
                  .replace('dxgkrnl!DxgNotifyInterruptCB', '0x50012a30'))
        commands.write_text(script + '\nq\n', encoding='ascii')
        proc = subprocess.run([debugger, '-z', initial, '-sins', '-y', symbols, '-cf', commands],
                              capture_output=True, timeout=45)
        listing = proc.stdout.decode(errors='replace')
        armed = r'^R20_TEST_BP25\s+R20_TEST_BP28\s+R20_OS_PROBES_ARMED\s+R16_CAPTURE_END$'
        if (proc.returncode or not re.search(armed, listing, re.M)
                or (draft / 'event540.bin').read_bytes() != first_payload):
            raise RuntimeError('first 540 arm\n' + listing[-5500:])
        cases.append('event540-reaches-both-os-install-commands')
        etw_regs = {1: SYSTEM+0x57df8, 3: 10, 4: STACK+0x20, 30: SYSTEM+0x20550}
        setup = 'r @$t8=0x11\nr @$t9=0x12\nr @$t4=0'
        slots = [(0, 'I', 0), (4, 'I', 31), (8, 'I', 1), (0x10, 'Q', 0x1234), (0x18, 'Q', 17)]
        check('etw-completed', 'on-177.kd', SYSTEM+0x11678, etw_regs, slots, setup,
              r'^R20_ETW177 .*FENCE=11 TYPE=1 PACKET=0 SEQ=1f')
        slots[1], slots[2], slots[-1] = (4, 'I', 34), (8, 'I', 2), (0x18, 'Q', 18)
        check('etw-preempted', 'on-177.kd', SYSTEM+0x11678, etw_regs, slots, setup,
              r'^R20_ETW177 .*FENCE=12 TYPE=2')
        check('etw-foreign-fence', 'on-177.kd', SYSTEM+0x11678, etw_regs, slots,
              setup.replace('t9=0x12', 't9=0x13') + '\n.echo FOREIGN_FENCE',
              r'^FOREIGN_FENCE', r'^R20_ETW177 ')
        check('etw-foreign-descriptor', 'on-177.kd', SYSTEM+0x11678,
              etw_regs | {1: SYSTEM+0x57fd8}, slots, setup,
              r'^R20_ETW_BINDING_MISMATCH', r'^R20_ETW177 ')
        check('reset-cpu-store', 'on-2ad518.kd', QCDX+0x2ad518,
              {8: 17, 10: PAGE, 20: ENGINE, 22: 0}, [],
              'r @$t17=2\nr @$t3=@$thread\nr @$t11=0x60010000',
              r'^R20_CPU_START_TO_DONE .*SOURCE=11 .*START=11 DONE=11')
        check('irq23-start-done', 'on-1b770.kd', QCDX+0x1b770,
              {20: ENGINE, 21: 17, 22: 16, 23: STACK+0x200},
              [(0x30, 'I', 0x800000)], '',
              r'^R20_IRQ23 .*START=11 DONE=10 MASKED=800000')
        synth = {1: SYSTEM+0x4a160, 2: STACK+0x20}
        syn_setup = 'r @$t3=@$thread\nr @$t8=0x11\n.echo SYNTH_READY'
        syn_slots = [(0x20, 'Q', 0x70000000), (0x28, 'Q', STACK+0x30), (0x30, 'I', 2),
                     (0x38, 'I', 2), (0x3c, 'I', 17), (0x40, 'Q', 0)]
        check('scheduler-type2', 'on-sched-notify.kd', SYSTEM+0x4a7f0, synth, syn_slots,
              syn_setup, r'^R20_SCHED_NOTIFY .*TYPE=2 FIELD8=2 FIELD_C=11 FIELD10=0 FIELD14=0')
        check('scheduler-foreign-node', 'on-sched-notify.kd', SYSTEM+0x4a7f0, synth,
              syn_slots + [(0x40, 'I', 1)], syn_setup, r'^SYNTH_READY', r'^R20_SCHED_NOTIFY ')
        reset_setup = ('r @$t17=2\nr @$t10=0x60000000\nr @$t11=0x60010000\n'
                       'r @$t3=@$thread\nr @$t2=@sp+0x100')
        reset_regs = {0: 0, 20: 0x60000000, 23: STACK+0x100}
        check('reset-return', 'on-29a3e0.kd', QCDX+0x29a3e0, reset_regs,
              [(0x108, 'I', 17)], reset_setup, r'^R20_RESET_RETURN .*STATUS=0 ABORTED=11 .*DONE=11')
        check('reset-foreign-args', 'on-29a3e0.kd', QCDX+0x29a3e0,
              reset_regs | {23: STACK+0x200}, [], reset_setup + '\n.echo FOREIGN_ARGS',
              r'^FOREIGN_ARGS', r'^R20_RESET_RETURN ')
    return {'archive_replay': 'PASS', 'signed_image_and_os_checks': 'PASS', 'cdb_cases': cases}


if __name__ == '__main__':
    print(json.dumps(verify(), indent=2))
