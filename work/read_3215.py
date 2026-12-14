# -*- coding: utf-8 -*-
import json

with open(r"C:\Users\localuser\.gemini\antigravity\brain\def55663-d184-417f-997b-7dcbcabcbef1\.system_generated\logs\transcript_full.jsonl", "r", encoding="utf-8") as f:
    for i in range(3215, 3235):
        line = [l for j, l in enumerate(open(r"C:\Users\localuser\.gemini\antigravity\brain\def55663-d184-417f-997b-7dcbcabcbef1\.system_generated\logs\transcript_full.jsonl", "r", encoding="utf-8")) if j == i]
        if line:
            data = json.loads(line[0])
            tp = data.get("type")
            calls = data.get("tool_calls", [])
            cnt = str(data.get("content", ""))
            print(f"=== {i} ({tp}) ===")
            if calls:
                print("Calls:", calls)
            if cnt:
                print("Content:", cnt[:300])
