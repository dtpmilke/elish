"""Generate r20 observation scripts for the existing signed r16 image."""
import argparse
import hashlib
import importlib.util
from pathlib import Path
import struct

import pefile

HERE = Path(__file__).resolve().parent
spec = importlib.util.spec_from_file_location('r19_prepare', HERE.parent / 'hfi1r19/prepare.py')
r19 = importlib.util.module_from_spec(spec)
spec.loader.exec_module(r19)
from trigger import CV, RSDS, SYSTEM_IMAGE, verify_emitter

Q = 'qcdxkm8250'
S = 'dxgmms2'
MAGIC = f'poi({Q}+0x35c000)==0x3230515249363152'
H = f'poi({Q}+0x35c048)'
ETW_RVA = 0x11678
ETW_DESC = 0x57df8
SYNTH_RVA = 0x4a7f0
QCDX_SHA = 'dde785bc8eb26de4a57b6856cf3c8a87af8cfd9630a3d047ea0515c3f9878ee1'
QCDX_SITES = {
    0x1b770: 'e33340b9', 0x1b76c: '8801b836', 0x1b2c0: '150140b9', 0x1b2c4: '160940b9',
    0x1e26c: '280900b9', 0x299fd0: 'f353bca9', 0x29a1ac: '60023fd6',
    0x29a1b0: 'f303002a', 0x29a2d0: '937a38b8', 0x29a350: '60023fd6',
    0x29a3ac: 'ec0a00b9', 0x29a3e0: 'fd7bc1a8',
    0x2aece8: 'e9fffff0', 0x2aecec: '29810e91', 0x2aecf0: '682603a9',
    0x2ad4dc: '490900b9', 0x2ad510: '480140b9', 0x2ad514: '480900b9', 0x2ad518: 'e00314aa',
}


def verify_sites():
    verify_emitter()
    driver = (HERE.parent / 'hfi1r16/candidate/qcdxkm8250.signed.sys').read_bytes()
    if hashlib.sha256(driver).hexdigest() != QCDX_SHA:
        raise ValueError('Unexpected QCDX image')
    pe = pefile.PE(data=driver, fast_load=True)
    os_pe = pefile.PE(str(SYSTEM_IMAGE), fast_load=True)
    for image, sites in ((pe, QCDX_SITES),
                         (os_pe, {ETW_RVA: '7aceff97', SYNTH_RVA: '00013fd6',
                                  0x11608: 'e31701a9', 0x11610: 'e41b0029', 0x11618: 'e70b00b9',
                                  0x1fab4: '27008052', 0x2051c: '866240b9', 0x20570: '47008052',
                                  0x3e7fc: 'd5d5ff97', 0x3e800: 'fa03002a', 0x3ec30: '662e0094',
                                  0x4a714: 'e83300b9', 0x4a718: 'e2270729', 0x4a76c: 'f53300b9',
                                  0x4a7d8: 'e2830091', 0x4a7dc: 'e92302a9', 0x4a1e4: '9920ff97',
                                  ETW_DESC: 'b1000111000008000100000000000040'})):
        for rva, expected in sites.items():
            if image.get_data(rva, len(expected) // 2).hex() != expected:
                raise ValueError(f'Unexpected instruction/descriptor at {rva:#x}')


def guard(test, body, reject=None):
    action = '.if (' + test + ') { ' + body + ' }'
    if reject:
        action += ' .else { .echo ' + reject + ' }'
    return action


def log(label, fields):
    layout = ' '.join(f'{key}=%{fmt}' for key, fmt, _ in fields)
    values = ','.join(value for _, _, value in fields)
    return f'.printf "{label} {layout}\\n",{values}'


def snapshot(label, fields):
    # Resident RAM and existing trace heads. No device register reads.
    heads = [('RAW_HEAD', 'I64x', f'poi({Q}+0x35c108)'),
             ('DONE_HEAD', 'I64x', f'poi({Q}+0x35c110)'),
             ('NOTIFY_HEAD', 'I64x', f'poi({Q}+0x35c128)')]
    page_fields = [('PAGE', 'p', '@$t7'), ('START', 'x', 'dwo(@$t7)'),
                   ('DONE', 'x', 'dwo(@$t7+8)'), ('PREEMPT', 'x', 'dwo(@$t7+0x10)'),
                   ('RPTR_RAM', 'x', 'dwo(@$t7+0x18)'), ('PRED28', 'x', 'dwo(@$t7+0x28)'),
                   ('TS30', 'x', 'dwo(@$t7+0x30)')]
    sample = log(label, fields + page_fields + heads)
    page = guard('(@$t7!=0) & ($vvalid(@$t7,0x34)!=0)', sample, 'R20_PAGE_UNREADABLE')
    return guard('(@$t11!=0) & ($vvalid(@$t11,0x2a0)!=0)',
                 'r @$t7=poi(@$t11+0x298); ' + page, 'R20_ENGINE_UNREADABLE')


def action(rva, body):
    return guard(f'(@pc=={Q}+{rva:#x}) & ({MAGIC})', body, 'R20_QCDX_BINDING_MISMATCH') + '; gc\n'


def os_binding():
    return [f'(dwo({S}+{CV+4*n:#x})=={word:#x})'
            for n, (word,) in enumerate(struct.iter_unpack('<I', RSDS))]


def event177():
    binding = [f'(@pc=={S}+{ETW_RVA:#x})', f'(@x1=={S}+{ETW_DESC:#x})',
               '(wo(@x1)==0xb1)', '(@w3==0xa)', '(@x4==@sp+0x20)',
               '($vvalid(@sp,0x20)!=0)', *os_binding()]
    line = log('R20_ETW177', [
        ('THREAD', 'p', '@$thread'), ('CALLER', 'p', '@lr'),
        ('CTX', 'p', 'poi(@sp+0x10)'), ('FENCE', 'I64x', 'poi(@sp+0x18)'),
        ('TYPE', 'x', 'dwo(@sp+8)'), ('PACKET', 'x', 'dwo(@sp)'),
        ('SEQ', 'x', 'dwo(@sp+4)'),
    ])
    match = ('((dwo(@sp+8)==1) & (poi(@sp+0x18)==@$t8)) | '
             '((dwo(@sp+8)==2) & (poi(@sp+0x18)==@$t9))')
    sample = line + '; k 0n12; r @$t4=@$t4+1; .if (@$t4==8) { bc 25 }'
    return guard(' & '.join(binding), guard(match, sample),
                 'R20_ETW_BINDING_MISMATCH') + '; gc\n'


def scheduler_notify():
    binding = [f'(@pc=={S}+{SYNTH_RVA:#x})', f'(@x1=={S}+0x4a160)',
               '(@x2==@sp+0x20)', '($vvalid(@sp+0x20,0x28)!=0)', *os_binding()]
    sample = log('R20_SCHED_NOTIFY', [
        ('THREAD', 'p', '@$thread'), ('GLOBAL', 'p', 'poi(@sp+0x20)'),
        ('TYPE', 'x', 'dwo(@sp+0x30)'), ('FIELD8', 'x', 'dwo(@sp+0x38)'),
        ('FIELD_C', 'x', 'dwo(@sp+0x3c)'), ('FIELD10', 'x', 'dwo(@sp+0x40)'),
        ('FIELD14', 'x', 'dwo(@sp+0x44)'),
    ])
    match = ('((dwo(@sp+0x30)==1) & (dwo(@sp+0x38)==@$t8) & (dwo(@sp+0x3c)==0) & (dwo(@sp+0x40)==0)) | '
             '((dwo(@sp+0x30)==2) & (dwo(@sp+0x3c)==@$t8) & (dwo(@sp+0x40)==0) & (dwo(@sp+0x44)==0))')
    body = guard('(@$t3!=0) & (@$thread==@$t3) & (poi(@sp+0x28)==@sp+0x30)',
                 guard(match, sample + '; k 0n10; r @$t19=1; bc 28'))
    return guard(' & '.join(binding), body, 'R20_SCHED_BINDING_MISMATCH') + '; gc\n'


def prepare(out):
    verify_sites()
    out = out.resolve()
    r19.prepare(out)
    path = r19.previous.kd_path
    preset = out / 'preset.kd'
    reset = out / 'on-299fd0.kd'
    owner = '(@$t17==1) & (@x0==@$t10) & (@x1!=0) & ($vvalid(@x1,0xc)!=0)'
    same_call = ('(@$t17==2) & (@$thread==@$t3) & (@x20==@$t10) & (@x23==@$t2) '
                 '& ($vvalid(@x23,0xc)!=0)')
    enter = snapshot('R20_RESET_ENTRY', [
        ('A', 'p', '@x0'), ('ARG', 'p', '@x1'), ('THREAD', 'p', '@$thread'),
        ('CALLER', 'p', '@lr'), ('ABORTED_IN', 'x', 'dwo(@x1+8)'),
    ])
    relay = out / 'on-29a1b0.kd'
    advance = out / 'on-29a2d0.kd'
    store = out / 'on-2ad518.kd'
    returned = out / 'on-29a3e0.kd'
    enter += (f'; r @$t2=@x1; r @$t3=@$thread; r @$t17=2; '
              f'bp20 {Q}+0x2ad518 "$$><{path(store)}"; '
              f'bp26 {Q}+0x29a3e0 "$$><{path(returned)}"; '
              f'bp27 {Q}+0x29a1b0 "$$><{path(relay)}"; '
              f'bp29 {Q}+0x29a2d0 "$$><{path(advance)}"; '
              'bc 14; bc 15; bc 16; bc 18; bc 21; bc 17')
    reset.write_text(action(0x299fd0, guard(owner, guard('(dwo(@x1)==0) & (dwo(@x1+4)==0)',
                     log('R19_RESET', [('A', 'p', '@x0'), ('NODE', 'x', 'dwo(@x1)')]) + '; ' + enter))), encoding='ascii')

    relay.write_text(action(0x29a1b0, guard(same_call, snapshot('R20_PRIVATE_RETURN', [
        ('ARG', 'p', '@x23'), ('TARGET', 'p', '@x19'), ('STATUS', 'x', '@w0'),
        ('SCRATCH', 'x', 'dwo(@x20+0x4a20)'),
    ]))), encoding='ascii')
    advance.write_text(action(0x29a2d0, guard(same_call, log('R20_RECOVERY_ADVANCE', [
        ('OLD', 'x', 'dwo(@x20+0x4a20)'), ('NEW', 'x', '@w19'), ('ARG', 'p', '@x23'),
    ]))), encoding='ascii')
    # Both branches converge here after their own stores; w22 selects the source.
    cpu_store = ('(@$t17==2) & (@$thread==@$t3) & (@x20==@$t11) & '
                 '(@x10!=0) & ($vvalid(@x20,0x2a0)!=0)')
    store_fields = [('H', 'p', '@x20'), ('MODE', 'x', '@w22'),
                    ('SOURCE', 'x', '@w8'), ('DEST', 'p', '@x10+8')]
    alternate = store_fields.copy()
    alternate[2] = ('SOURCE', 'x', '@w9')
    write = guard('(@x10==poi(@x20+0x298))',
                  guard('@w22==0', snapshot('R20_CPU_START_TO_DONE', store_fields)) + '; ' +
                  guard('@w22!=0', snapshot('R20_CPU_HEADER_TO_DONE', alternate)))
    store.write_text(action(0x2ad518, guard(cpu_store, write)), encoding='ascii')

    end = snapshot('R20_RESET_RETURN', [
        ('A', 'p', '@x20'), ('ARG', 'p', '@x23'), ('THREAD', 'p', '@$thread'),
        ('STATUS', 'x', '@w0'), ('ABORTED', 'x', 'dwo(@x23+8)'),
    ])
    returned.write_text(action(0x29a3e0, guard(same_call, end +
                        '; r @$t17=3; bc 19; bc 20; bc 26; bc 27; bc 29')), encoding='ascii')

    irq = log('R20_IRQ23', [
        ('H', 'p', '@x20'), ('OUT', 'p', '@x23'), ('START', 'x', '@w21'),
        ('DONE', 'x', '@w22'), ('MASKED', 'x', 'dwo(@sp+0x30)'),
        ('RAW_HEAD', 'I64x', f'poi({Q}+0x35c108)'),
    ])
    deferred = log('R20_CPU_DEFERRED_STORE', [
        ('H', 'p', '@x0'), ('SRC', 'x', '@w8'), ('DEST', 'p', '@x9+8'),
        ('OLD', 'x', 'dwo(@x9+8)'), ('CALLER', 'p', '@lr'),
    ])
    for num, site, body in (
        (18, 0x1b770, guard(f'(@x20!=0) & (@x20=={H})', irq)),
        (19, 0x1e26c, guard(f'(@x0!=0) & (@x0=={H}) & ($vvalid(@x0,0x2a0)!=0)',
                           guard('(@x9!=0) & (@x9==poi(@x0+0x298)) & ($vvalid(@x9+8,4)!=0)', deferred))),
    ):
        script = out / f'on-{site:x}.kd'
        script.write_text(action(site, body), encoding='ascii')
        with preset.open('a', encoding='ascii') as stream:
            stream.write(f'bu{num} {Q}+{site:#x} "$$><{path(script)}"\n')

    emitter = out / 'on-177.kd'
    emitter.write_text(event177(), encoding='ascii')
    synth = out / 'on-sched-notify.kd'
    synth.write_text(scheduler_notify(), encoding='ascii')
    arm = (f'r @$t8=poi(@sp+0x10)+1; r @$t9=poi(@sp+0x18); r @$t4=0; r @$t19=0; r @$t3=0; '
           f'bp25 {S}+{ETW_RVA:#x} "$$><{path(emitter)}"; '
           f'bp28 {S}+{SYNTH_RVA:#x} "$$><{path(synth)}"; .echo R20_OS_PROBES_ARMED; ')
    event = out / 'on-event.kd'
    original = event.read_text(encoding='ascii')
    mark = 'r @$t17=1; .echo R16_CAPTURE_END'
    if original.count(mark) != 1:
        raise ValueError('Unexpected first TDR script')
    event.write_text(original.replace(mark, arm + mark), encoding='ascii')
    post = out / 'on-post.kd'
    original = post.read_text(encoding='ascii')
    mark = '.echo R16_POST_CAPTURE_END'
    if original.count(mark) != 1:
        raise ValueError('Unexpected post IRQ script')
    close = '.if (@$t4<8) { bc 25 }; .if (@$t19==0) { bc 28 }; '
    post.write_text(original.replace(mark, close + mark), encoding='ascii')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--out', required=True, type=Path)
    prepare(parser.parse_args().out)
