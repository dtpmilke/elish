import hivex
import struct

def find_node(h, node, name):
    for c in h.node_children(node):
        if h.node_name(c).lower() == name.lower():
            return c
    return None

def get_dword(h, node, valname):
    v = h.node_get_value(node, valname)
    if not v: return None
    t, d = h.value_value(v)
    if t == 4 and len(d) >= 4:
        return struct.unpack('<I', d[:4])[0]
    return (t, d)

# 1. SYSTEM
h_sys = hivex.Hivex('/mnt/c/elish-pc/work/SYSTEM')
r = h_sys.root()
cs = find_node(h_sys, r, 'ControlSet001')
ctrl = find_node(h_sys, cs, 'Control')
cc = find_node(h_sys, ctrl, 'CrashControl')
print("CrashControl AutoReboot:", get_dword(h_sys, cc, 'AutoReboot'))

gd = find_node(h_sys, ctrl, 'GraphicsDrivers')
print("GraphicsDrivers TdrDelay:", get_dword(h_sys, gd, 'TdrDelay') if gd else "NO GD")
print("GraphicsDrivers TdrDdiDelay:", get_dword(h_sys, gd, 'TdrDdiDelay') if gd else "NO GD")

pwr = find_node(h_sys, find_node(h_sys, ctrl, 'Session Manager'), 'Power')
print("Power HiberbootEnabled:", get_dword(h_sys, pwr, 'HiberbootEnabled') if pwr else "NO PWR")

svcs = find_node(h_sys, cs, 'Services')
qcdx = find_node(h_sys, svcs, 'QCDX')
print("QCDX Start:", get_dword(h_sys, qcdx, 'Start') if qcdx else "NO QCDX")

# 2. SOFTWARE
h_soft = hivex.Hivex('/mnt/c/elish-pc/work/SOFTWARE')
rs = h_soft.root()
qcom = find_node(h_soft, rs, 'QCOM')
if qcom:
    drv = find_node(h_soft, qcom, 'Drivers')
    dxkmd = find_node(h_soft, drv, 'DxKMD') if drv else None
    if dxkmd:
        print("DxKMD DDRHighestBankBit:", get_dword(h_soft, dxkmd, 'DDRHighestBankBit'))
        print("DxKMD UBWCEnable:", get_dword(h_soft, dxkmd, 'UBWCEnable'))
        print("DxKMD PreventPowerCollapse:", get_dword(h_soft, dxkmd, 'PreventPowerCollapse'))
    else:
        print("No DxKMD node")
else:
    print("No QCOM node")

# 3. BCD
h_bcd = hivex.Hivex('/mnt/c/elish-pc/work/BCD_live')
rb = h_bcd.root()
objs = find_node(h_bcd, rb, 'Objects')
win11 = find_node(h_bcd, objs, '{596fbf81-f006-11ee-9d5e-82c6af99b68e}')
el = find_node(h_bcd, win11, 'Elements')
print("BCD SafeBoot 25000080 exists:", find_node(h_bcd, el, '25000080') is not None)
bm = find_node(h_bcd, objs, '{9dea862c-5cdd-4e70-acc1-f32b344d4795}')
bmel = find_node(h_bcd, bm, 'Elements')
print("BCD Resume 23000006 exists:", find_node(h_bcd, bmel, '23000006') is not None)
