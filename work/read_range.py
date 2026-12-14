# -*- coding: utf-8 -*-
import json

with open(r"C:\Users\localuser\.gemini\antigravity\brain\def55663-d184-417f-997b-7dcbcabcbef1\.system_generated\logs\transcript.jsonl", "r", encoding="utf-8") as f:
    for i, line in enumerate(f):
        if 1900 <= i <= 2091:
            data = json.loads(line)
            src = data.get("source")
            tp = data.get("type")
            calls = data.get("tool_calls", [])
            for c in calls:
                if isinstance(c, dict):
                    fn = c.get("function", {})
                    name = fn.get("name")
                    args = fn.get("arguments", "")
                    print(f"[{i}] {name}: {str(args)[:150]}")
