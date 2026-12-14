import hivex, sys
h = hivex.Hivex(sys.argv[1], write=False)
paths = [r"ControlSet001\Enum\ROOT\NVTBB\0000",
         r"ControlSet001\Enum\PCI\VEN_17CB&DEV_1101&SUBSYS_010817CB&REV_01\4&354dc085&0&0000"]
for p in paths:
    cur = h.root()
    ok = True
    for part in p.split("\\"):
        cur = h.node_get_child(cur, part) if cur is not None else None
        if cur is None:
            ok = False; break
    if not ok:
        print(p, "-> NODE MISSING"); continue
    d = {}
    for v in h.node_values(cur):
        k = h.value_key(v); t = h.value_type(v)[0]; data = h.value_value(v)[1]
        d[k] = (t, data)
    def s(k):
        return d[k][1].decode("utf-16le", "replace").rstrip("\x00") if k in d else "-"
    print(p.split("\\")[2], "/", p.split("\\")[3], "| values:", len(d))
    print("   Service=", s("Service"), "| Driver=", s("Driver"))
    print("   DeviceDesc=", s("DeviceDesc")[:50], "| ConfigFlags=", int.from_bytes(d["ConfigFlags"][1], "little") if "ConfigFlags" in d else "-")
