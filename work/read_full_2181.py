# -*- coding: utf-8 -*-
import json

with open(r"C:\Users\localuser\.gemini\antigravity\brain\def55663-d184-417f-997b-7dcbcabcbef1\.system_generated\logs\transcript_full.jsonl", "r", encoding="utf-8") as f:
    for i, line in enumerate(f):
        if 2181 <= i <= 2400:
            data = json.loads(line)
            calls = data.get("tool_calls", [])
            for c in calls:
                if isinstance(c, dict):
                    name = c.get("name")
                    args = c.get("args", {})
                    if name == "run_command":
                        cmd = args.get("CommandLine", "")
                        print(f"[{i}] {cmd[:150]}")
