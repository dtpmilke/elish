import Evtx.Evtx as evtx
import xml.etree.ElementTree as ET
import glob

def dump_last_events(evtx_path, n=20):
    print(f"\n=== {evtx_path} (Last {n} events) ===")
    records = []
    try:
        with evtx.Evtx(evtx_path) as log:
            for record in log.records():
                records.append(record.xml())
    except Exception as e:
        print(f"Error reading evtx: {e}")
        return
    print(f"Total records: {len(records)}")
    for xml_str in records[-n:]:
        try:
            root = ET.fromstring(xml_str)
            ns = {'ns': 'http://schemas.microsoft.com/win/2004/08/events/event'}
            sys = root.find('ns:System', ns)
            eid = sys.find('ns:EventID', ns).text
            time = sys.find('ns:TimeCreated', ns).attrib.get('SystemTime')
            provider = sys.find('ns:Provider', ns).attrib.get('Name')
            
            # Extract EventData or UserData message/text
            data_texts = []
            ed = root.find('ns:EventData', ns)
            if ed is not None:
                for child in ed:
                    t = child.text
                    name = child.attrib.get('Name', '')
                    if t:
                        data_texts.append(f"{name}={t}" if name else t)
            details = " | ".join(data_texts[:4])
            print(f"[{time}] ID={eid:4} [{provider}]: {details[:120]}")
        except Exception as e:
            print(f"Error parsing event record: {e}")

dump_last_events('/mnt/c/elish-pc/work/latest_evtx/Microsoft-Windows-Kernel-Boot%4Operational.evtx', 20)
dump_last_events('/mnt/c/elish-pc/work/latest_evtx/System.evtx', 25)
dump_last_events('/mnt/c/elish-pc/work/latest_evtx/Application.evtx', 15)
