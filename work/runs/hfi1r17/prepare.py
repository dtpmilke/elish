"""Build a first-engine-timeout capture for the existing signed r16 miniport."""
import argparse
import hashlib
from pathlib import Path
import sys

import pefile

HERE = Path(__file__).resolve().parent
R16 = HERE.parent / 'hfi1r16'
sys.path.insert(0, str(R16))
from capture import stop_commands
from trigger import generate, kd_path


def add_cp_register_trace(out):
    from cp_queue import verify_image
    verify_image()
    action = out/'on-cp-regs.kd'
    action.write_text(
        '.if ((@pc==qcdxkm8250+0x190a4) & (dwo(@pc)==0x52800037) & '
        '($vvalid(@x25,0x140)!=0) & ($vvalid(@sp+0x78,0x38)!=0)) { '
        'r @$t5=poi(@x25+0x20)-0x10; .if (($vvalid(@$t5,0x13c0)!=0) & '
        '(poi(@x25)==qcdxkm8250+0x14c270) & (poi(qcdxkm8250+0x14c288)==qcdxkm8250+0x1fc60)) { '
        '.if ((poi(@$t5+0x13b8)==@x25) & (dwo(@$t5+0x78)==0xdeadbeef)) { '
        '.printf "R17_CP_REGS H=%p D=%p RB=%p WPTR=%x RPTR=%x CAP=%x CTL=%x '
        'IB1=%p REM1=%x IB2=%p REM2=%x\\n", @$t5,@x25,poi(@sp+0x78),'
        'dwo(@sp+0x80),dwo(@sp+0x84),dwo(@sp+0x88),dwo(@sp+0x8c),'
        'poi(@sp+0x90),dwo(@sp+0x98),poi(@sp+0xa0),dwo(@sp+0xa8) } } }; gc\n',
        encoding='ascii')
    preset = out/'preset.kd'
    addition = f'bu21 qcdxkm8250+0x190a4 "$$><{kd_path(action)}"\n'
    content = preset.read_text(encoding='ascii')
    if addition not in content:
        if 'bu21 ' in content:
            raise ValueError('Preset already uses ID21')
        preset.write_text(content+addition, encoding='ascii')
    post = out/'on-post.kd'
    content = post.read_text(encoding='ascii')
    if '; bc 21; bc 24' not in content:
        if content.count('; bc 24 }') != 1:
            raise ValueError('Unrecognized post marker')
        post.write_text(content.replace('; bc 24 }','; bc 21; bc 24 }'), encoding='ascii')


def prepare(out):
    from cp_queue import capture_commands

    signed = (R16 / 'candidate/qcdxkm8250.signed.sys').read_bytes()
    if hashlib.sha256(signed).hexdigest() != 'dde785bc8eb26de4a57b6856cf3c8a87af8cfd9630a3d047ea0515c3f9878ee1':
        raise ValueError('Unexpected driver')
    pe = pefile.PE(data=signed, fast_load=True)
    sequence = bytes.fromhex('096449f90a0040f92b0940b94b1d20b9094048f9')
    if pe.get_data(0x1a950, len(sequence)) != sequence:
        raise ValueError('Unexpected WPTR publication instructions')
    out = out.resolve()
    commands = stop_commands(out / 'ring.bin')
    commands.append('bc 22')
    generate(out, commands)
    (out / 'cp.kd').write_text('\n'.join(capture_commands(out))+'\n', encoding='ascii')
    # w11 still contains the DWORD actually stored in CP_RB_WPTR. x9 is
    # the descriptor used to load it. Avoid debugger reads from live MMIO.
    action = out / 'on-wptr.kd'
    action.write_text(
        '.if ((@pc==qcdxkm8250+0x1a960) & (dwo(qcdxkm8250+0x1a95c)==0xb9201d4b)'
        ' & (poi(qcdxkm8250+0x35c000)==0x3230515249363152)) { '
        '.printf "R17_PUBLISHED H=%p DESC=%p CORE=%p WPTR=%x DESC_C=%x\\n",'
        ' @x0,@x9,@x10,@w11,dwo(@x9+0xc); gc } .else { .echo R17_WPTR_BINDING_MISMATCH }\n',
        encoding='ascii')
    preset = out / 'preset.kd'
    with preset.open('a', encoding='ascii') as stream:
        stream.write(f'bu22 qcdxkm8250+0x1a960 "$$><{kd_path(action)}"\n')
    add_cp_register_trace(out)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--out', type=Path, required=True)
    prepare(parser.parse_args().out)
