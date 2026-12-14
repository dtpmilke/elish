import hivex
import struct
import shutil

src = '/mnt/c/elish-pc/work/BCD_EXACT'
dst = '/mnt/c/elish-pc/work/BCD_safemode'

shutil.copyfile(src, dst)
h = hivex.Hivex(dst, write=True)

def find_node(node, name):
    for c in h.node_children(node):
        if h.node_name(c) == name:
            return c
    return None

root = h.root()
objects = find_node(root, 'Objects')

# Main Windows 11 entry
win11_guid = '{596fbf81-f006-11ee-9d5e-82c6af99b68e}'
win11 = find_node(objects, win11_guid)
elements = find_node(win11, 'Elements')

# 1. Add SafeBoot Minimal: 25000080 = 0 (Integer QWORD)
n_safe = find_node(elements, '25000080')
if n_safe is None:
    n_safe = h.node_add_child(elements, '25000080')
h.node_set_value(n_safe, {'key': 'Element', 't': 3, 'value': struct.pack('<Q', 0)})
print("Set SafeBoot Minimal (25000080 = 0)")

# 2. Set BootMenuPolicy to Legacy: 250000c2 = 0 (Integer QWORD)
n_menu = find_node(elements, '250000c2')
if n_menu is None:
    n_menu = h.node_add_child(elements, '250000c2')
h.node_set_value(n_menu, {'key': 'Element', 't': 3, 'value': struct.pack('<Q', 0)})
print("Set BootMenuPolicy Legacy (250000c2 = 0)")

# 3. In bootmgr: set timeout to 10 seconds: 25000004 = 10
bootmgr = find_node(objects, '{9dea862c-5cdd-4e70-acc1-f32b344d4795}')
bm_elements = find_node(bootmgr, 'Elements')
n_timeout = find_node(bm_elements, '25000004')
if n_timeout is None:
    n_timeout = h.node_add_child(bm_elements, '25000004')
h.node_set_value(n_timeout, {'key': 'Element', 't': 3, 'value': struct.pack('<Q', 10)})
print("Set bootmgr Timeout = 10s")

# 4. Ensure no 23000006 in bootmgr
n_resume = find_node(bm_elements, '23000006')
if n_resume is not None:
    h.node_delete_child(n_resume)
    print("Deleted 23000006 from bootmgr")

# Commit changes
h.commit(dst)
print("Successfully committed BCD_safemode!")

# Verify
h_ver = hivex.Hivex(dst)
r_ver = h_ver.root()
objs_ver = find_node(r_ver, 'Objects')
w_ver = find_node(objs_ver, win11_guid)
el_ver = find_node(w_ver, 'Elements')
for name in ['25000080', '250000c2']:
    n = find_node(el_ver, name)
    v = h_ver.node_get_value(n, 'Element')
    t, d = h_ver.value_value(v)
    print(f"VERIFY {name}: type={t}, data={d.hex()}")
