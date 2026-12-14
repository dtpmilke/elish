"""Generate the r19 KD scripts locally for a fresh output directory."""
import argparse
import importlib.util
from pathlib import Path
import sys

import pefile

HERE = Path(__file__).resolve().parent
R17 = HERE.parent / 'hfi1r17'
sys.path.insert(0, str(R17))
spec = importlib.util.spec_from_file_location('r17_prepare', R17 / 'prepare.py')
previous = importlib.util.module_from_spec(spec)
spec.loader.exec_module(previous)


def kd_guard(test, body, reject):
    return '.if (' + test + ') { ' + body + ' } .else { .echo R19_SKIP_' + reject + ' }'


def publication():
    # x0 and x9 are the engine and actual descriptor at the pinned WPTR store.
    # The IRQ writer can publish its independent engine identity later.
    sample = ('.printf "R19_PROGRESS H=%p PAGE=%p WPTR=%x DESC_C=%x START=%x DONE=%x '
              'RPTR=%x IRQ_H=%p\\n",@x0,@$t7,@w11,dwo(@x9+0xc),dwo(@$t7),'
              'dwo(@$t7+8),dwo(@$t7+0x18),@$t6')
    body = kd_guard('(poi(@x0+0x19e8)==@$t7+0x18)', sample, 'PROGRESS_SHADOW')
    body = kd_guard('(@$t7!=0) & ($vvalid(@$t7,0x1c)!=0)', body, 'PROGRESS_PAGE')
    body = 'r @$t7=poi(@x0+0x298); ' + body
    body = kd_guard('(poi(@x0+0x12c8)==@x9) & (dwo(@x9)==0x4000)', body, 'PROGRESS_DESC')
    body = kd_guard('(@$t6==0) | (@$t6==@x0)', body, 'PROGRESS_FOREIGN_IRQ_ENGINE')
    body = kd_guard('(@x0!=0) & ($vvalid(@x0,0x19f0)!=0)', body, 'PROGRESS_ENGINE')
    body = ('.printf "R17_PUBLISHED H=%p DESC=%p CORE=%p WPTR=%x DESC_C=%x\\n",'
            '@x0,@x9,@x10,@w11,dwo(@x9+0xc); r @$t6=poi(qcdxkm8250+0x35c048); ' + body)
    body = kd_guard('(@x9!=0) & ($vvalid(@x9,0x10)!=0)', body, 'PROGRESS_HEADER')
    return ('.if ((@pc==qcdxkm8250+0x1a960) & (dwo(qcdxkm8250+0x1a95c)==0xb9201d4b) '
            '& (poi(qcdxkm8250+0x35c000)==0x3230515249363152)) { ' + body +
            '; gc } .else { .echo R17_WPTR_BINDING_MISMATCH }\n')


def collector():
    sample = (
        '.printf "R19_CP_REGS A=%p H=%p D=%p ROOT=%p START=%x DONE=%x '
        'RB=%p WPTR=%x RPTR=%x CAP=%x CTL=%x IB1=%p REM1=%x IB2=%p REM2=%x\\n",'
        '@$t5,@$t6,@x25,poi(@$t6+0x13e0),dwo(@$t7),dwo(@$t7+8),'
        'poi(@sp+0x78),dwo(@sp+0x80),dwo(@sp+0x84),dwo(@sp+0x88),'
        'dwo(@sp+0x8c),poi(@sp+0x90),dwo(@sp+0x98),poi(@sp+0xa0),dwo(@sp+0xa8)')
    body = 'r @$t7=poi(@$t6+0x298); ' + kd_guard('$vvalid(@$t7,0x18)!=0', sample, 'PAGE')
    body = kd_guard('(poi(@$t5+0x638)==@$t6) & (poi(@$t6+0x13b8)==@x25) & '
                    '(poi(@x25+0x20)==poi(@$t6+0x10)) & (poi(@x25+0x50)==@$t6+0x280) & '
                    '(poi(@x25)==qcdxkm8250+0x14c270) & '
                    '(poi(qcdxkm8250+0x14c288)==qcdxkm8250+0x1fc60)', body, 'OWNER')
    body = kd_guard('($vvalid(@$t5,0x640)!=0) & ($vvalid(@$t6,0x13e8)!=0) & '
                    '($vvalid(@x25,0x58)!=0) & ($vvalid(@sp+0x78,0x38)!=0)',body,'RANGE')
    body = 'r @$t5=poi(qcdxkm8250+0x35c040); r @$t6=poi(qcdxkm8250+0x35c048); ' + body
    body = kd_guard('(@pc==qcdxkm8250+0x190a4) & (dwo(@pc)==0x52800037) & '
                    '(@w0==1) & (@x19==qcdxkm8250+0x1fc60) & '
                    '(poi(qcdxkm8250+0x35c000)==0x3230515249363152)', body, 'SITE')
    return '.echo R19_CP_HIT; ' + body + '; gc\n'


def prepare(out):
    out = out.resolve()
    if out.exists():
        raise ValueError('Use a new directory for a fresh run')
    pe = pefile.PE(str(previous.R16/'candidate/qcdxkm8250.signed.sys'), fast_load=True)
    probes = [
        (14, 0x18330, 'f353bba9', 'R19_COLLECT H=%p', '@x0'),
        (15, 0x18524, '880c0034', 'R19_COLLECT_FLAG FLAG=%x', '@w8'),
        (16, 0x185d0, 'a8020035', 'R19_COLLECT_IRQL IRQL=%x', '@w8'),
        (17, 0x299fd0, 'f353bca9', 'R19_RESET A=%p NODE=%x', '@x0,dwo(@x1)'),
    ]
    for _, site, code, _, _ in probes:
        if pe.get_data(site,4) != bytes.fromhex(code):
            raise ValueError(f'Unexpected code at {site:x}')
    previous.prepare(out)
    (out/'on-wptr.kd').write_text(publication(),encoding='ascii')
    (out/'on-cp-regs.kd').write_text(collector(), encoding='ascii')
    event = out/'on-event.kd'
    content = event.read_text(encoding='ascii')
    if content.count('.echo R16_CAPTURE_END') != 1:
        raise ValueError('Unexpected first-TDR action')
    event.write_text(content.replace('.echo R16_CAPTURE_END',
                                     'r @$t17=1; .echo R16_CAPTURE_END'),encoding='ascii')
    with (out/'preset.kd').open('a',encoding='ascii') as stream:
        stream.write('r @$t17=0\n.echo R19_WINDOW_START\n')
        for num, site, _, label, args in probes:
            action = out/f'on-{site:x}.kd'
            cleanup = ''
            if num == 17:
                cleanup = ('.if ((@$t17==1) & (@x0==@$t10) & (dwo(@x1)==0)) '
                           '{ bc 14; bc 15; bc 16; bc 21; bc 17 }; ')
            action.write_text(f'.printf "{label}\\n",{args}; {cleanup}gc\n',encoding='ascii')
            stream.write(f'bu{num} qcdxkm8250+0x{site:x} "$$><{previous.kd_path(action)}"\n')
    post = out/'on-post.kd'
    body = post.read_text(encoding='ascii')
    if body.count('; bc 21; bc 24 }') != 1:
        raise ValueError('Unexpected cleanup')
    # Completion notification can precede a natural diagnostic collection.
    post.write_text(body.replace('; bc 21; bc 24 }','; bc 24 }'),encoding='ascii')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--out', required=True, type=Path)
    prepare(parser.parse_args().out)
