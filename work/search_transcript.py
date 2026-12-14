# -*- coding: utf-8 -*-
import json

with open(r"C:\Users\localuser\.gemini\antigravity\brain\def55663-d184-417f-997b-7dcbcabcbef1\.system_generated\logs\transcript.jsonl", "r", encoding="utf-8") as f:
    for i, line in enumerate(f):
        if any(w in line for w in ["ребут", "uef", "андроид", "не нашел", "в андроид", "нев образе"]):
            data = json.loads(line)
            src = data.get("source")
            tp = data.get("type")
            cnt = str(data.get("content", ""))[:140].replace("\n", " ")
            print(f"{i}: {src} | {tp} | {cnt}")
