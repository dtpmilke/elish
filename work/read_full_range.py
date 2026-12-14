# -*- coding: utf-8 -*-
import json

with open(r"C:\Users\localuser\.gemini\antigravity\brain\def55663-d184-417f-997b-7dcbcabcbef1\.system_generated\logs\transcript_full.jsonl", "r", encoding="utf-8") as f:
    for i, line in enumerate(f):
        if 1900 <= i <= 2091:
            data = json.loads(line)
            calls = data.get("tool_calls", [])
            for c in calls:
                if isinstance(c, dict):
                    fn = c.get("function", {})
                    name = fn.get("name")
                    args = fn.get("arguments", "")
                    if name == "run_command":
                        cmd = json.loads(args).get("CommandLine", "") if isinstance(args, str) else args.get("CommandLine", "")
                        print(f"[{i}] {cmd[:180]}")
