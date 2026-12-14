# -*- coding: utf-8 -*-
import re
src = open("ref-sm8250.c", encoding="utf-8", errors="replace").read()
for m in re.finditer(r"static struct qcom_icc_bcm (bcm_\w+) = \{(.*?)\};", src, re.S):
    name, body = m.group(1), m.group(2)
    ka = re.search(r"\.keepalive = (\w+)", body)
    nm = re.search(r"\.name = \"(\w+)\"", body)
    nn = re.search(r"\.num_nodes = (\d+)", body)
    if ka:
        print("%-12s name=%-6s keepalive=%-5s num_nodes=%s" % (
            name, nm.group(1) if nm else "?", ka.group(1), nn.group(1) if nn else "?"))
