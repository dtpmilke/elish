from Registry import Registry
r=Registry.Registry('20261213-132139/SYSTEM')
base='ControlSet%03d\\'%r.open('Select').value('Current').value()
def show(path, fields):
    key=r.open(base+path)
    print(key.path(), {v.name():v.value() for v in key.values() if v.name() in fields.split()})
    return key
show(r'Services\nvtbb','Panel Start Type ImagePath NvtIdlePollMs')
dev=show(r'Enum\ROOT\NVTBB\0000','Driver Service UpperFilters LowerFilters ConfigFlags')
show('Control\\Class\\'+dev.value('Driver').value(),'InfPath DriverVersion MatchingDeviceId')
