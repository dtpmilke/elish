import Evtx.Evtx as evtx
import xml.etree.ElementTree as ET

def parse_last_chunks(evtx_path, max_records=25):
    print(f"\n=== {evtx_path} ===", flush=True)
    try:
        with evtx.Evtx(evtx_path) as log:
            chunks = list(log.chunks())
            print(f"Total chunks: {len(chunks)}", flush=True)
            records = []
            for chunk in chunks[-3:]:
                for r in chunk.records():
                    records.append(r.xml())
            
            print(f"Records in last 3 chunks: {len(records)}", flush=True)
            for xml_str in records[-max_records:]:
                try:
                    root = ET.fromstring(xml_str)
                    ns = {'ns': 'http://schemas.microsoft.com/win/2004/08/events/event'}
                    sys_elem = root.find('ns:System', ns)
                    eid = sys_elem.find('ns:EventID', ns).text
                    time = sys_elem.find('ns:TimeCreated', ns).attrib.get('SystemTime')
                    provider = sys_elem.find('ns:Provider', ns).attrib.get('Name')
                    
                    data_texts = []
                    ed = root.find('ns:EventData', ns)
                    if ed is not None:
                        for child in ed:
                            t = child.text
                            name = child.attrib.get('Name', '')
                            if t:
                                data_texts.append(f"{name}={t}" if name else t)
                    details = " | ".join(data_texts[:4])
                    print(f"[{time}] ID={eid:4} [{provider}]: {details[:130]}", flush=True)
                except Exception as ex:
                    pass
    except Exception as e:
        import traceback
        traceback.print_exc()

parse_last_chunks('/mnt/c/elish-pc/work/latest_evtx/Microsoft-Windows-Kernel-Boot%4Operational.evtx', 20)
parse_last_chunks('/mnt/c/elish-pc/work/latest_evtx/System.evtx', 25)
parse_last_chunks('/mnt/c/elish-pc/work/latest_evtx/Application.evtx', 20)
