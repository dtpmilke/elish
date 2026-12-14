# -*- coding: utf-8 -*-
import json

with open(r"C:\Users\localuser\.gemini\antigravity\brain\def55663-d184-417f-997b-7dcbcabcbef1\.system_generated\logs\transcript_full.jsonl", "r", encoding="utf-8") as f:
    for i, line in enumerate(f):
        if 1900 <= i <= 1910:
            data = json.loads(line)
            calls = data.get("tool_calls", [])
            if calls:
                print(f"[{i}] {calls}")
