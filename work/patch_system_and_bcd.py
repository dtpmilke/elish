import hivex
import struct
import shutil

def find_node(h, node, name):
    for c in h.node_children(node):
        if h.node_name(c).lower() == name.lower():
            return c
    return None

def set_dword(h, node, name, val):
    data = struct.pack('<I', val)
    h.node_set_value(node, {'key': name, 't': 4, 'value': data})
    print(f"Set DWORD {name} = {val} (0x{val:x})")

def get_dword(h, node, valname):
    v = h.node_get_value(node, valname)
    if not v: return None
    t, d = h.value_value(v)
    if t == 4 and len(d) >= 4:
        return struct.unpack('<I', d[:4])[0]
    return (t, d)

# ==========================================
# 1. PATCH SYSTEM HIVE
# ==========================================
sys_path = '/mnt/c/elish-pc/work/SYSTEM'
h_sys = hivex.Hivex(sys_path, write=True)
r_sys = h_sys.root()
cs = find_node(h_sys, r_sys, 'ControlSet001')
ctrl = find_node(h_sys, cs, 'Control')

# CrashControl: AutoReboot = 0
cc = find_node(h_sys, ctrl, 'CrashControl')
if cc is None:
    cc = h_sys.node_add_child(ctrl, 'CrashControl')
set_dword(h_sys, cc, 'AutoReboot', 0)

# GraphicsDrivers: TdrDelay = 20, TdrDdiDelay = 30, TdrLevel = 3
gd = find_node(h_sys, ctrl, 'GraphicsDrivers')
if gd is None:
    gd = h_sys.node_add_child(ctrl, 'GraphicsDrivers')
set_dword(h_sys, gd, 'TdrDelay', 20)
set_dword(h_sys, gd, 'TdrDdiDelay', 30)
set_dword(h_sys, gd, 'TdrLevel', 3)

# Power: HiberbootEnabled = 0
sm = find_node(h_sys, ctrl, 'Session Manager')
pwr = find_node(h_sys, sm, 'Power')
if pwr is not None:
    set_dword(h_sys, pwr, 'HiberbootEnabled', 0)

# Services\QCDX: Start = 3
svcs = find_node(h_sys, cs, 'Services')
qcdx = find_node(h_sys, svcs, 'QCDX')
if qcdx is not None:
    set_dword(h_sys, qcdx, 'Start', 3)

h_sys.commit(sys_path)
print("Committed SYSTEM hive successfully!")

# Verify SYSTEM
h_sys_v = hivex.Hivex(sys_path)
r = h_sys_v.root()
cs = find_node(h_sys_v, r, 'ControlSet001')
ctrl = find_node(h_sys_v, cs, 'Control')
cc = find_node(h_sys_v, ctrl, 'CrashControl')
print("VERIFY CrashControl AutoReboot:", get_dword(h_sys_v, cc, 'AutoReboot'))

# ==========================================
# 2. PATCH BCD (REMOVE SAFEBOOT)
# ==========================================
bcd_path = '/mnt/c/elish-pc/work/BCD_live'
h_bcd = hivex.Hivex(bcd_path, write=True)
r_bcd = h_bcd.root()
objs = find_node(h_bcd, r_bcd, 'Objects')

# Win11 object
win11_guid = '{596fbf81-f006-11ee-9d5e-82c6af99b68e}'
win11 = find_node(h_bcd, objs, win11_guid)
el = find_node(h_bcd, win11, 'Elements')

# Delete SafeBoot 25000080 if present
n_safe = find_node(h_bcd, el, '25000080')
if n_safe is not None:
    h_bcd.node_delete_child(n_safe)
    print("Deleted SafeBoot element 25000080 from Windows entry!")
else:
    print("SafeBoot element 25000080 not found (already clean)")

# Bootmgr object: confirm no resume object
bm = find_node(h_bcd, objs, '{9dea862c-5cdd-4e70-acc1-f32b344d4795}')
bmel = find_node(h_bcd, bm, 'Elements')
n_res = find_node(h_bcd, bmel, '23000006')
if n_res is not None:
    h_bcd.node_delete_child(n_res)
    print("Deleted ResumeObject 23000006 from bootmgr!")
else:
    print("ResumeObject 23000006 not present in bootmgr (clean)")

h_bcd.commit(bcd_path)
print("Committed BCD_live successfully!")

# Verify BCD
h_bcd_v = hivex.Hivex(bcd_path)
r_v = h_bcd_v.root()
objs_v = find_node(h_bcd_v, r_v, 'Objects')
w_v = find_node(h_bcd_v, objs_v, win11_guid)
el_v = find_node(h_bcd_v, w_v, 'Elements')
print("VERIFY BCD SafeBoot exists:", find_node(h_bcd_v, el_v, '25000080') is not None)
