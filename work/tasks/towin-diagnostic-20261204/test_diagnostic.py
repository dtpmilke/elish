import hashlib
import os
from pathlib import Path
import re
import shutil
import subprocess
import unittest
from zipfile import ZipFile


ROOT = Path(__file__).resolve().parent
SCRIPT_PATH = ROOT / 'assets/read-slots.sh'
SCRIPT = SCRIPT_PATH.read_text(encoding='utf-8')


class Diagnostic(unittest.TestCase):
    def test_read_only_probes(self):
        self.assertEqual(re.findall(r'''^probe '[^']+' "\$bootctl" (.+)$''', SCRIPT, re.M), [
            'hal-info', 'get-number-slots', 'get-current-slot', 'get-active-boot-slot',
            'is-slot-bootable 0', 'is-slot-bootable 1', 'is-slot-marked-successful 0',
            'is-slot-marked-successful 1', 'get-snapshot-merge-status',
        ])
        self.assertNotRegex(SCRIPT, r'set-active|mark-boot|\breboot\b|\bdd\b')
        self.assertEqual(re.findall(r'/dev/block/[^ \n]+', SCRIPT), ['/dev/block/by-name/boot_b'])
        self.assertIn('head -c "$image_bytes" "$boot_b"', SCRIPT)
        for guard in ('ROOT_REQUIRED', 'DEVICE_MISMATCH', 'ANDROID_NOT_READY', 'BOOTCTL_MISSING'):
            self.assertLess(SCRIPT.index(guard), SCRIPT.index('probe()'))

    def test_shell_replay(self):
        shell = os.environ.get('ELISH_TEST_SHELL') or shutil.which('sh')
        if shell is None and os.name == 'nt':
            shell = r'C:\Program Files\Git\bin\bash.exe'
        if not shell:
            self.skipTest('POSIX shell is unavailable')
        try:
            check = subprocess.run([shell, '-c', 'exit 0'], capture_output=True, timeout=5)
        except FileNotFoundError:
            self.skipTest('POSIX shell is unavailable')
        if check.returncode == 3221225794 and b'NtCreateDirectoryObject' in check.stderr:
            self.skipTest('Windows sandbox prevents Git Bash from starting')
        self.assertEqual(check.returncode, 0, check.stderr)

        script = (SCRIPT.replace('/system/bin/id', 'fixture_id')
                  .replace('/system/bin/getprop', 'fixture_getprop')
                  .replace('/data/adb/magisk/bootctl', 'fixture_bootctl')
                  .replace('/system/bin/bootctl', 'fixture_system_bootctl')
                  .replace('[ ! -x "$bootctl" ]', '! command -v "$bootctl" >/dev/null'))
        fixtures = '''
fixture_id() { printf '%s\\n' "$fixture_uid"; }
fixture_getprop() {
    case "$1" in
        ro.product.device) echo "$fixture_device";;
        ro.serialno) echo "$fixture_serial";;
        sys.boot_completed) echo "$fixture_ready";;
        ro.boot.slot_suffix) echo _a;;
        ro.boot.bootreason) echo bootloader;;
    esac
}
fixture_bootctl() { echo "PROBE:$*"; return "$fixture_probe_code"; }
'''
        cases = [
            ('0', 'elish', 'ELISH_SERIAL', '1', '0', 0, 'PROBE:get-active-boot-slot'),
            ('0', 'elish', 'ELISH_SERIAL', '1', '70', 0, 'rc=70'),
            ('2000', 'elish', 'ELISH_SERIAL', '1', '0', 20, 'ROOT_REQUIRED'),
            ('0', 'nabu', 'ELISH_SERIAL', '1', '0', 21, 'DEVICE_MISMATCH'),
            ('0', 'elish', 'wrong', '1', '0', 21, 'DEVICE_MISMATCH'),
            ('0', 'elish', 'ELISH_SERIAL', '0', '0', 22, 'ANDROID_NOT_READY'),
        ]
        for uid, model, serial, ready, probe_code, expected, marker in cases:
            with self.subTest(uid=uid, model=model, serial=serial, ready=ready, probe_code=probe_code):
                variables = (f'fixture_uid={uid} fixture_device={model} fixture_serial={serial} '
                             f'fixture_ready={ready} fixture_probe_code={probe_code}\n')
                run = subprocess.run([shell], input=variables + fixtures + script,
                                     encoding='utf-8', capture_output=True, timeout=5)
                self.assertEqual(run.returncode, expected, run.stderr)
                self.assertIn(marker, run.stdout)
                self.assertEqual(run.stdout.count('PROBE:'), 0 if expected else 9)

    def test_read_only_image_check(self):
        shell = os.environ.get('ELISH_TEST_SHELL') or shutil.which('sh')
        if shell is None and os.name == 'nt':
            shell = r'C:\Program Files\Git\bin\bash.exe'
        if not shell:
            self.skipTest('POSIX shell is unavailable')
        try:
            check = subprocess.run([shell, '-c', 'exit 0'], capture_output=True, timeout=5)
        except FileNotFoundError:
            self.skipTest('POSIX shell is unavailable')
        if check.returncode == 3221225794 and b'NtCreateDirectoryObject' in check.stderr:
            self.skipTest('Windows sandbox prevents Git Bash from starting')
        self.assertEqual(check.returncode, 0, check.stderr)

        script = (SCRIPT.replace('/system/bin/id', 'fixture_id')
                  .replace('/system/bin/getprop', 'fixture_getprop')
                  .replace('/system/bin/toybox', 'fixture_toybox')
                  .replace('[ ! -b "$boot_b" ]', '[ "$fixture_block" != yes ]'))
        fixtures = """
fixture_id() { echo 0; }
fixture_getprop() {
    case "$1" in
        ro.product.device) echo elish;;
        ro.serialno) echo ELISH_SERIAL;;
        sys.boot_completed) echo 1;;
    esac
}
fixture_toybox() {
    case "$1" in
        head)
            [ "$2" = "-c" ] && [ "$3" = 2000896 ] &&
                [ "$4" = /dev/block/by-name/boot_b ] && [ "$fixture_read" = yes ]
            ;;
        sha256sum)
            printf '%s  -\n' "$fixture_digest"
            ;;
        *) return 127 ;;
    esac
}
set -- image
"""
        expected = 'b635aaca79b5c25d79bf10758851a70a8eb2db7f74bc019fd1e0731e71d3fec2'
        cases = [
            ('yes', 'yes', expected, 0, 'BOOT_B_BDFSID_PREFIX_MATCH'),
            ('yes', 'yes', '0' * 64, 25, 'BOOT_B_BDFSID_MISMATCH'),
            ('no', 'yes', expected, 24, 'BOOT_B_READ_FAILED'),
            ('yes', 'no', expected, 24, 'BOOT_B_READ_FAILED'),
        ]
        for block, read, digest, result, marker in cases:
            with self.subTest(block=block, read=read, result=result):
                variables = (f'fixture_block={block} fixture_read={read} '
                             f'fixture_digest={digest}\n')
                run = subprocess.run([shell], input=variables + fixtures + script,
                                     encoding='utf-8', capture_output=True, timeout=5)
                self.assertEqual(run.returncode, result, run.stderr)
                self.assertIn(marker, run.stdout)

    def test_artifact(self):
        artifact = 'elish-slot-diagnostic-2.2-unsigned.apk'
        with ZipFile(ROOT / 'out' / artifact) as apk:
            self.assertIsNone(apk.testzip())
            self.assertEqual(set(apk.namelist()), {
                'classes.dex', 'AndroidManifest.xml', 'resources.arsc', 'assets/read-slots.sh',
            })
            self.assertEqual(apk.read('assets/read-slots.sh'), SCRIPT_PATH.read_bytes())
            dex = apk.read('classes.dex')
            self.assertIn(b'read-slots.sh', dex)
            self.assertIn(b'set -- image', dex)
            self.assertNotIn(b'reboot-to-fastboot', dex)

    def test_image_identity(self):
        image = ROOT.parents[2] / 'data/xe/elish-gpu/next/img/Mu-elish-dcvs1-pep12c-soid3-bdfsid.img'
        data = image.read_bytes()
        self.assertIn(f'image_bytes={len(data)}\n', SCRIPT)
        self.assertIn(f'expected={hashlib.sha256(data).hexdigest()}\n', SCRIPT)


if __name__ == '__main__':
    unittest.main()
