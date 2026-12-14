import os
import xml.etree.ElementTree as ET
import re

tasks_dir = r"C:\elish-pc\work\pulled_tasks"

results = []

for root_dir, dirs, files in os.walk(tasks_dir):
    for fn in files:
        full_path = os.path.join(root_dir, fn)
        rel_path = os.path.relpath(full_path, tasks_dir)
        try:
            with open(full_path, "rb") as f:
                data = f.read()
            # Decode
            try:
                text = data.decode("utf-16")
            except Exception:
                text = data.decode("utf-8", "ignore")
            # Clean namespace
            xml_clean = re.sub(r'\sxmlns="[^"]+"', '', text)
            root = ET.fromstring(xml_clean)
            
            # Check enabled
            enabled = root.findtext(".//Settings/Enabled", "true").lower()
            if enabled == "false":
                continue
            
            # Triggers
            triggers = []
            for trg in root.findall(".//Triggers/*"):
                t_en = trg.findtext("Enabled", "true").lower()
                if t_en != "false":
                    triggers.append(trg.tag)
            
            # Actions
            actions = []
            for act in root.findall(".//Actions/Exec"):
                cmd = act.findtext("Command", "")
                args = act.findtext("Arguments", "")
                actions.append(f"{cmd} {args}".strip())
                
            principals = []
            for p in root.findall(".//Principals/Principal"):
                u = p.findtext("UserId", "")
                lt = p.findtext("LogonType", "")
                principals.append(f"{u}({lt})")
                
            results.append({
                "path": rel_path,
                "triggers": triggers,
                "actions": actions,
                "principals": principals
            })
        except Exception as e:
            # print(f"Error {rel_path}: {e}")
            pass

print(f"Total enabled tasks parsed: {len(results)}\n")

print("=== TASKS WITH LOGON OR SESSION TRIGGERS ===")
for r in results:
    if any("Logon" in t or "Session" in t for t in r["triggers"]):
        print(f"Task: {r['path']}")
        print(f"  Triggers: {r['triggers']}")
        print(f"  Principals: {r['principals']}")
        print(f"  Actions: {r['actions']}")
        print()

print("=== CUSTOM ELISH TASKS ===")
for r in results:
    if "elish" in r["path"].lower() or any("elish" in a.lower() for a in r["actions"]):
        print(f"Task: {r['path']}")
        print(f"  Triggers: {r['triggers']}")
        print(f"  Principals: {r['principals']}")
        print(f"  Actions: {r['actions']}")
        print()
