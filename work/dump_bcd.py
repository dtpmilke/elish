import hivex
import struct
import binascii

h = hivex.Hivex('/mnt/c/elish-pc/work/live_hives/BCD')

def get_node(path):
    curr = h.root()
    for part in path.strip('\\').split('\\'):
        found = None
        for c in h.node_children(curr):
            if h.node_name(c).lower() == part.lower():
                found = c
                break
        if not found: return None
        curr = found
    return curr

objects_node = get_node('Objects')
if not objects_node:
    print("No Objects node in BCD")
    exit(0)

# Well known GUIDs
well_known = {
    '{9dea862c-5cdd-4e70-acc1-f32b344d4795}': '{bootmgr}',
    '{fa926493-6f1c-4193-a414-5c32b3568023}': '{fwbootmgr}',
    '{b2721d73-1db4-4c62-bf78-c5203822c85f}': '{memdiag}',
    '{7ea2e1ac-2e61-4728-aaa3-896d9d0a9f0e}': '{default/resume}',
    '{d1576483-e18d-4e96-a8a2-a89c9e8a7c2b}': '{badmemory}',
    '{0ce49934-cb4b-4e0b-8877-3d0e2e0d7e0e}': '{globalsettings}',
}

# Well known BCD Element IDs:
elements_map = {
    '11000001': 'Device',
    '12000002': 'Path',
    '12000004': 'Description',
    '12000005': 'PreferredLocale',
    '21000001': 'OsDevice',
    '22000002': 'SystemRoot',
    '23000003': 'ResumeObject',
    '25000020': 'AutoRecoveryEnabled',
    '25000021': 'RecoverySequence',
    '25000022': 'RecoveryEnabled',
    '25000080': 'SafeBoot',
    '250000c2': 'BootStatusPolicy',
    '26000024': 'TestSigning',
    '26000025': 'NoIntegrityChecks',
    '26000020': 'Debug',
    '24000001': 'DisplayOrder',
}

for obj in h.node_children(objects_node):
    guid = h.node_name(obj)
    alias = well_known.get(guid.lower(), '')
    print(f"\n==========================================")
    print(f"OBJECT: {guid} {alias}")
    
    el_node = None
    for c in h.node_children(obj):
        if h.node_name(c).lower() == 'elements':
            el_node = c
            break
            
    if not el_node:
        continue
        
    for el in h.node_children(el_node):
        el_id = h.node_name(el)
        el_name = elements_map.get(el_id.lower(), el_id)
        
        # Read 'Element' value
        val = None
        for v in h.node_values(el):
            if h.value_key(v).lower() == 'element':
                t, val = h.value_value(v)
                break
        if val is None:
            continue
            
        # Try to format
        formatted = ""
        if len(val) == 1:
            formatted = f"Boolean: {bool(val[0])} (0x{val[0]:02x})"
        elif len(val) == 4:
            v_int = struct.unpack('<I', val)[0]
            formatted = f"DWORD: {v_int} (0x{v_int:08x})"
        elif len(val) == 8:
            v_int = struct.unpack('<Q', val)[0]
            formatted = f"QWORD: {v_int} (0x{v_int:016x})"
        else:
            try:
                # String UTF-16LE
                s = val.decode('utf-16le').strip('\x00')
                if s.isprintable() and len(s) > 0:
                    formatted = f"String: '{s}'"
            except:
                pass
            if not formatted:
                formatted = f"Bytes[{len(val)}]: {binascii.hexlify(val[:32]).decode()}..."
                
        print(f"  [{el_name}] ({el_id}): {formatted}")
