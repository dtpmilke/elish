# -*- coding: utf-8 -*-
import json

with open(r"C:\Users\localuser\.gemini\antigravity\brain\def55663-d184-417f-997b-7dcbcabcbef1\.system_generated\logs\transcript.jsonl", "r", encoding="utf-8") as f:
    for i, line in enumerate(f):
        if i in [1463, 1900, 2091, 3817, 3823, 3875, 3890, 3943, 3947]:
            data = json.loads(line)
            src = data.get("source")
            cnt = str(data.get("content", ""))
            print(f"=== STEP {i} ({src}) ===")
            print(cnt[:800])
            print("...\n")
