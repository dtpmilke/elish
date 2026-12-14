import re

dll_path = r"C:\elish-pc\work\pulled_gpu\qcdx\qcdx11arm64xum8250.dll"
with open(dll_path, "rb") as f:
    data = f.read()

print("File size:", len(data))

# Search for interesting keys
keys = ["Flush", "TLB", "UBWC", "Cache", "UCHE", "Glyph", "DirectWrite", "Atlas", "Coherent", "Sync", "Wait", "Submit"]
for k in keys:
    # ASCII
    m_ascii = re.findall(rf"[A-Za-z0-9_]*{k}[A-Za-z0-9_]*".encode('ascii'), data, re.IGNORECASE)
    # UTF-16LE
    pattern_u16 = b"".join(bytes([c, 0]) for c in rf"[A-Za-z0-9_]*{k}[A-Za-z0-9_]*".encode('ascii'))
    # simpler u16 regex:
    m_u16 = [m.decode('utf-16le') for m in re.findall(b"(?:[A-Za-z0-9_]\x00){3,}", data) if k.lower() in m.decode('utf-16le').lower()]
    
    unique_matches = set([m.decode('latin1') for m in m_ascii] + m_u16)
    filtered = [s for s in unique_matches if len(s) > 4 and len(s) < 50]
    if filtered:
        print(f"\n--- Matches for {k} ---")
        for s in sorted(filtered)[:20]:
            print(f"  {s}")
