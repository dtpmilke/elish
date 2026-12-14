"""Read the boot image and the CrashControl keys of archived SYSTEM hives."""

from hashlib import sha256
from pathlib import Path
import runpy
import struct

import capstone
import pefile
from Registry import Registry


ROOT = Path(__file__).resolve().parents[4]
IMAGE_SHA = 'e190c0b04d2e3bb0c018101f1501b7ba5d63126ae0e14aa3cf391ae6fab77fdf'
RESET_GUID = '4b28e4c7-ff36-4e10-93cf-a82159e777c5'


def inspect_image():
    firmware = runpy.run_path(str(ROOT / 'work/tasks/nokd-20261115/verify_uefi_baseline.py'))
    image = firmware['BASE']
    assert sha256(image.read_bytes()).hexdigest() == IMAGE_SHA
    files = firmware['extract'](image)
    facp, = [data for kind, data in firmware['sections'](files[firmware['ACPI']])
             if kind == 0x19 and data.startswith(b'FACP')]
    assert len(facp) >= 131 and struct.unpack_from('<I', facp, 4)[0] == len(facp)
    flags = struct.unpack_from('<I', facp, 112)[0]
    arch = struct.unpack_from('<H', facp, 129)[0]
    print(f'FACP revision={facp[8]} bytes={len(facp)} sha256={sha256(facp).hexdigest()} '
          f'raw_sum_mod256={sum(facp) % 256} flags=0x{flags:x} '
          f'reset_reg_supported={bool(flags & (1 << 10))} hardware_reduced={bool(flags & (1 << 20))}')
    print(f'FACP ARM_BOOT_ARCH=0x{arch:x} psci={bool(arch & 1)} use_hvc={bool(arch & 2)}')
    print(f'FACP raw_reset_gas={facp[116:128].hex()} raw_reset_value={facp[128]}')
    body = files[RESET_GUID]
    print(f'FFS {RESET_GUID} {firmware["ui_name"](body)}')
    raw, = [data for kind, data in firmware['sections'](body) if kind == 0x10]
    pe = pefile.PE(data=raw)
    print(f'PE sha256={sha256(raw).hexdigest()} entry_rva=0x{pe.OPTIONAL_HEADER.AddressOfEntryPoint:x}')
    ranges = ((0x100b0, 0x100ec), (0x10180, 0x10190), (0x10510, 0x10510),
              (0x10720, 0x10724), (0x10748, 0x10748))
    decoder = capstone.Cs(capstone.CS_ARCH_ARM64, capstone.CS_MODE_ARM)
    for first, last in ranges:
        for instruction in decoder.disasm(pe.get_data(first, last - first + 4), first):
            print(f'RVA 0x{instruction.address:x}: {instruction.mnemonic} {instruction.op_str}')


def inspect_hives():
    backup = ROOT / 'work/tasks/gpu-wddm-from-scratch-20261206/render-only-arm64/qcpep-icb-ab'
    known = [ROOT / 'work/tasks/clean-install-20261206/gpu-ssh/elish-adreno-rollback-20261207-154247176/SYSTEM.hiv']
    known.extend(sorted(backup.glob('Elish-SYSTEM-before-pil-*-20261208.hiv')))
    for path in known:
        hive = Registry.Registry(str(path))
        current = hive.open('Select').value('Current').value()
        key = hive.open(f'ControlSet{current:03d}\\Control\\CrashControl')
        print(f'{path.relative_to(ROOT)} Current={current} '
              f'AutoReboot={key.value("AutoReboot").value()} '
              f'CrashDumpEnabled={key.value("CrashDumpEnabled").value()} '
              f'CrashControl_LastWriteUTC={key.timestamp()}')


if __name__ == '__main__':
    inspect_image()
    inspect_hives()
