"""Offline production-command checks against the pinned P1X PE; no KD access.

Only -ValidateOnly is executed, using a nonexistent temporary KdDir. The PE
reader uses the section table directly so these tests need no extra packages.
"""
from pathlib import Path
import hashlib
import json
import re
import struct
import subprocess
import tempfile
import unittest


HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
BINARY = ROOT / 'work/dev/p1x/qcdxkm8250-s4a-p1x.unsigned.sys'
EXPECTED_SHA256 = '9a261773186e662603fb1478be184de0dee5418571c00edf02a55b2f9a6020ce'
FINGERPRINT = re.compile(
    r'dwo\(qcdxkm8250\+0x([0-9a-f]+)\)\s*==\s*0x([0-9a-f]+)', re.I)
REASON = re.compile(r'\[CP-PREFLIGHT-FAIL:([A-Z0-9_-]+)\]')


def pe_dword(data, rva):
    """Map an RVA to file-backed section bytes, rejecting virtual-only data."""
    if data[:2] != b'MZ':
        raise AssertionError('Not an MZ image')
    pe = struct.unpack_from('<I', data, 0x3c)[0]
    if data[pe:pe + 4] != b'PE\0\0':
        raise AssertionError('Not a PE image')
    count = struct.unpack_from('<H', data, pe + 6)[0]
    optional_size = struct.unpack_from('<H', data, pe + 20)[0]
    sections = pe + 24 + optional_size
    for index in range(count):
        section = sections + index * 40
        _, address, raw_size, raw_offset = struct.unpack_from('<IIII', data, section + 8)
        if address <= rva and rva + 4 <= address + raw_size:
            offset = raw_offset + rva - address
            if offset + 4 > len(data):
                raise AssertionError('RVA maps beyond PE file')
            return struct.unpack_from('<I', data, offset)[0]
    raise AssertionError(f'RVA 0x{rva:x} has no four file-backed bytes')


def verify_fingerprints(command, data):
    """Check every module DWORD equality, failing closed on missing coverage."""
    matches = list(FINGERPRINT.finditer(command))
    if not matches:
        raise AssertionError('No binary fingerprint comparisons found')
    # Do not silently skip module DWORD comparisons if their syntax changes.
    module_reads = re.findall(r'dwo\(qcdxkm8250\+', command, re.I)
    if len(module_reads) != len(matches):
        raise AssertionError('Unrecognized module DWORD fingerprint comparison')
    covered = set()
    for match in matches:
        rva, expected = (int(value, 16) for value in match.groups())
        actual = pe_dword(data, rva)
        if expected != actual:
            raise AssertionError(
                f'RVA 0x{rva:x}: command 0x{expected:08x} != PE 0x{actual:08x}')
        covered.add(rva)
    return covered


def guard_conditions(command):
    """Read balanced .if conditions, including nested pointer expressions."""
    conditions = []
    for match in re.finditer(r'\.if\s*\(', command):
        start = match.end()
        depth = 1
        end = start
        while depth and end < len(command):
            depth += (command[end] == '(') - (command[end] == ')')
            end += 1
        if depth:
            raise AssertionError('Unbalanced generated .if condition')
        conditions.append(command[start:end - 1])
    return conditions


class BinaryFingerprintTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data = BINARY.read_bytes()
        if hashlib.sha256(cls.data).hexdigest() != EXPECTED_SHA256:
            raise AssertionError('P1X PE SHA256 differs from pinned binary')
        cls.generated = {}
        # Both entry modes must generate the same validated command set. CP7
        # accepts HANG only; CP8 additionally accepts SMMU source epochs.
        with tempfile.TemporaryDirectory(prefix='cp-binary-', dir=HERE) as temporary:
            kd = Path(temporary) / 'never-created-kd'
            for script, kinds in [('driver-cp-snapshot.ps1', ['HANG']),
                                  ('driver-cp-snapshot8.ps1', ['HANG', 'SMMU'])]:
                for kind in kinds:
                    for mode in ['Install', 'Capture']:
                        args = ['pwsh', '-NoProfile', '-File', str(HERE / script),
                                '-Mode', mode, '-Tag', 'binary-check', '-KdDir', str(kd),
                                '-ValidateOnly']
                        if script.endswith('8.ps1'):
                            args += ['-SourceKind', kind]
                        result = subprocess.run(args, capture_output=True, text=True, timeout=30)
                        if result.returncode:
                            raise AssertionError(result.stdout + result.stderr)
                        if kd.exists():
                            raise AssertionError('ValidateOnly created its nonexistent KdDir')
                        cls.generated[script, kind, mode] = json.loads(result.stdout)

    def test_every_generated_command_matches_pe_bytes(self):
        all_coverage = set()
        for (script, kind, mode), generated in self.generated.items():
            commands = {key: value for key, value in generated.items() if key.endswith('Command')}
            self.assertEqual(set(commands), {'PreflightCommand', 'InstallCommand', 'CaptureCommand'})
            for name, command in commands.items():
                with self.subTest(script=script, kind=kind, mode=mode, command=name):
                    coverage = verify_fingerprints(command, self.data)
                    self.assertIn(0x190a4, coverage)
                    if kind == 'HANG' and name != 'CaptureCommand':
                        self.assertIn(0x1b794, coverage)
                    self.assertNotIn('0x52800038', command.lower())
                    all_coverage.update(coverage)
        self.assertTrue({0x190a4, 0x1b794} <= all_coverage)

    def test_old_mov_w24_constant_is_rejected(self):
        for identity, generated in self.generated.items():
            for name, command in generated.items():
                if not name.endswith('Command'):
                    continue
                with self.subTest(identity=identity, command=name):
                    mutated, count = re.subn(
                        r'(dwo\(qcdxkm8250\+0x190a4\)\s*==\s*)0x[0-9a-f]+',
                        r'\g<1>0x52800038', command, flags=re.I)
                    self.assertGreater(count, 0)
                    with self.assertRaisesRegex(AssertionError, r'RVA 0x190a4:.*!= PE'):
                        verify_fingerprints(mutated, self.data)

    def test_missing_or_unrecognized_coverage_fails_closed(self):
        for command in ['.echo no-fingerprints',
                        'dwo(qcdxkm8250+0x190a4) == unknown']:
            with self.subTest(command=command), self.assertRaises(AssertionError):
                verify_fingerprints(command, self.data)

    def test_preflight_has_unique_reason_for_every_gate(self):
        for identity, generated in self.generated.items():
            command = generated['PreflightCommand']
            conditions = guard_conditions(command)
            reasons = REASON.findall(command)
            shared = [
                ('H_VALID', '$vvalid(0xffff800000001000,0x1c00)'),
                ('H_MAGIC', 'dwo(0xffff800000001000+0x78) == 0xdeadbeef'),
                ('H_FLAGS', '(dwo(0xffff800000001000+0x7c) & 1) != 0'),
                ('H_D', 'poi(0xffff800000001000+0x13b8) == 0xffff800000003000'),
                ('D_VALID', '$vvalid(0xffff800000003000,0x140)'),
                ('D_VTABLE', 'poi(0xffff800000003000) == qcdxkm8250+0x14c270'),
                ('D_OWNER', 'poi(0xffff800000003000+0x20) == poi(0xffff800000001000+0x10)'),
                ('CP_OPCODE', f'dwo(qcdxkm8250+0x190a4) == 0x{pe_dword(self.data, 0x190a4):08x}'),
            ]
            expected = [('MODULE', 'qcdxkm8250 == 0xfffff80010000000')]
            if identity[1] == 'HANG':
                expected += [
                    ('SOURCE_PC', '@pc == qcdxkm8250+0x1b798'),
                    ('HANG_OPCODE', 'dwo(qcdxkm8250+0x1b794) == 0x52815f60'),
                    ('HANG_W0', '@w0 == 0xafb'),
                    ('HANG_X20', '@x20 == 0xffff800000001000'),
                    ('HANG_T18', '@x20 == @$t18'),
                ]
            else:
                expected += [
                    ('SOURCE_PC', '@pc == qcdxkm8250+0x3bac'),
                    ('SMMU_CONTEXT', '@x21 == 0xffff800000005000'),
                    ('SMMU_CONTEXT_VALID', '$vvalid(@x21,0x3c)'),
                    ('SMMU_STATUS', 'dwo(@x21+0x38) == 0'),
                    ('SMMU_OBJECT_NONNULL', 'poi(@x21+0x20) != 0'),
                    ('SMMU_OBJECT_KERNEL', '(poi(@x21+0x20) >> 0n48) == 0xffff'),
                    ('SMMU_OBJECT_ALIGN', '(poi(@x21+0x20) & 7) == 0'),
                    ('SMMU_OBJECT_VALID', '$vvalid(poi(@x21+0x20),0x640)'),
                    ('SMMU_H', 'poi(poi(@x21+0x20)+0x638) == 0xffff800000001000'),
                    ('T18_H', '@$t18 == 0xffff800000001000'),
                ]
            expected += shared
            with self.subTest(identity=identity):
                self.assertGreater(len(conditions), 0)
                self.assertEqual(len(reasons), len(conditions))
                self.assertEqual(len(set(reasons)), len(reasons))
                self.assertEqual(conditions, [condition for _, condition in expected])
                # Nested guards emit their .else branches from inside outward.
                self.assertEqual(reasons, [name for name, _ in reversed(expected)])
                branches = re.findall(r'\}\s*\.else\s*\{\s*\.echo\s+'
                                      r'\[DRIVER-CP-INSTALL-UNAVAILABLE\];\s*\.echo\s+'
                                      r'\[CP-PREFLIGHT-FAIL:([A-Z0-9_-]+)\]', command)
                self.assertEqual(branches, reasons)


if __name__ == '__main__':
    unittest.main(verbosity=2)
