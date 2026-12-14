import sys
from regipy.registry import RegistryHive

hive = RegistryHive(r"C:\elish-pc\work\SYSTEM_HIVE")

def dump_key(path):
    print(f"=== {path} ===")
    try:
        key = hive.get_key(path)
        for v in key.iter_values():
            val = v.value
            if isinstance(val, int):
                val_str = f"0x{val:08x} ({val})"
            else:
                val_str = str(val)
            print(f"  {v.name} ({v.value_type}): {val_str}")
        for sk in key.iter_subkeys():
            print(f"  [Subkey] {sk.name}")
    except Exception as e:
        print(f"  ERROR: {e}")

dump_key(r"ROOT\Select")
dump_key(r"ROOT\ControlSet001\Enum\ACPI\QCOM251B\2&daba3ff&0\Device Parameters\PGCM")
dump_key(r"ROOT\ControlSet001\Enum\ACPI\QCOM251B\2&daba3ff&0\Device Parameters\SubsystemLoad")
dump_key(r"ROOT\ControlSet001\Enum\ACPI\QCOM251B\2&daba3ff&0\Device Parameters\SubsystemLoad\ADSP")
dump_key(r"ROOT\ControlSet001\Enum\ACPI\QCOM251B\2&daba3ff&0\Device Parameters\SubsystemLoad\SLPI")
dump_key(r"ROOT\ControlSet001\Enum\ACPI\QCOM2519\2&daba3ff&0\Device Parameters\HWDRIPS")
dump_key(r"ROOT\ControlSet001\Control\CrashControl")
