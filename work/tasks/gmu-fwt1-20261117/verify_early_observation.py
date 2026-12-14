"""Independent offline review of isolated early-HFI preset and exact p1x bytes."""
from pathlib import Path
import hashlib
import json
import pefile

here = Path(__file__).resolve().parent
root = here.parents[2]
blob = (root/'work/dev/p1x/qcdxkm8250-s4a-p1x.unsigned.sys').read_bytes()
assert hashlib.sha256(blob).hexdigest() == '9a261773186e662603fb1478be184de0dee5418571c00edf02a55b2f9a6020ce'
pe = pefile.PE(data=blob)
expected = {0x10920:'fd7bbfa9', 0x2bec28:'ff0a0471', 0x2bec2c:'e1050054',
            0x2bec30:'a86e59b9', 0x2bec34:'09050011', 0x2bec38:'a96e19b9',
            0x2bec54:'e0928052', 0x2bec58:'3247f597'}
for rva, hexbytes in expected.items():
    off = pe.get_offset_from_rva(rva)
    assert blob[off:off+4].hex() == hexbytes, hex(rva)
assert any(s.Name.rstrip(b'\0') == b'.text' and
           s.VirtualAddress <= 0x10920 < s.VirtualAddress+s.Misc_VirtualSize and
           s.Characteristics & 0x08000000 for s in pe.sections)
original = (here/'preset-fwt3.kd').read_text(encoding='utf-8-sig').splitlines()
candidate_path = here/'kd-initial-review/preset-early-hfi.kd'
candidate = candidate_path.read_text(encoding='utf-8-sig').splitlines()
assert len(original) == 28 and len(candidate) == 30
old11 = next(x for x in original if x.startswith('bu11 '))
new11 = next(x for x in candidate if x.startswith('bu11 '))
assert '; ba14 ' in old11 and '; ba14 ' not in new11
assert new11 == old11[:old11.index('; ba14 ')] + old11[old11.index(' }; .if (@$t9 <= 0n12)'):]
assert [x for x in original if not x.startswith('bu11 ')] == [
    x for x in candidate if not x.startswith(('bu11 ', 'bu14 ', 'r $t17 ='))]
trap = next(x for x in candidate if x.startswith('bu14 '))
for required in ['qcdxkm8250+0x10920', '(@w0 == 0x497)', '(@lr == qcdxkm8250+0x2bec5c)',
                 'bd 14;', 'r $t18 = @x21', 'r $t17 = @x19', '[HFI-EARLY-STOP]', '.else { g }']:
    assert required in trap, required
assert candidate.index(trap) < candidate.index('bl')
print(json.dumps({'result':'ACCEPT_OFFLINE_PRESET_ONLY',
                  'preset_sha256':hashlib.sha256(candidate_path.read_bytes()).hexdigest(),
                  'commands':len(candidate), 'checked_instruction_rvas':[hex(x) for x in expected],
                  'limits':['Live breakpoint insertion and first-timeout capture not proven.',
                            'Old observer/capture guards are incompatible; adapt before live use.',
                            'No DTCM/MMIO reads added; firmware execution state still unresolved.']}, indent=2))
