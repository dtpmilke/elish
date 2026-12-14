# -*- coding: utf-8 -*-
import json

with open(r"C:\Users\localuser\.gemini\antigravity\brain\def55663-d184-417f-997b-7dcbcabcbef1\.system_generated\logs\transcript_full.jsonl", "r", encoding="utf-8") as f:
    for i, line in enumerate(f):
        if i in [3220, 3226, 3273, 3275, 3281]:
            data = json.loads(line)
            tp = data.get("type")
            cnt = str(data.get("content", ""))
            calls = data.get("tool_calls", [])
            print(f"[{i}] {tp}: calls={calls} cnt={cnt[:200]}")
