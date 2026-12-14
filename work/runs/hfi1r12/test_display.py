from pathlib import Path
import tempfile
import unittest
import xml.etree.ElementTree as ET

from display import DXGI, NS, PROVIDER, R11, inspect, flip
from test_kd_chain import ETW, LOG, NOTIFY, OWNER


class Display(unittest.TestCase):
    def test_original_disk_and_resident_traces(self):
        flip.verify()
        disk = inspect(R11/"live/disk-frame.xml", 10052)
        self.assertEqual(disk["dxg_binary_events"], {"21v2": 19})
        self.assertEqual(disk["dxg_events"], {252: 9})
        self.assertEqual([c["packets"][0]["sequence"] for c in disk["mpo_calls"]],
                         [115,195,268,335,398,477,537,593,661])
        self.assertTrue(all(c["returned"] == "0x0" for c in disk["mpo_calls"]))
        self.assertIsNone(disk["selected_output"])
        self.assertEqual(disk["statistics"], [dict(present=0,present_refresh=0,sync_refresh=7085,count=2555)])
        memory = inspect(R11/"live/kd-frame.xml", 10052)
        self.assertEqual(memory["dxg_events"], {252: 2, 541: 1})
        self.assertEqual(memory["vsync_timeout"][0]["present_id"], "0x169")
        self.assertFalse(memory["etw_to_qcdx"])

    def test_bridge_requires_identified_composition_and_layer(self):
        events = [(DXGI,55,{"pIDXGISwapChain":["25"], "NumPlanes":["1"]}),
                  (PROVIDER,26,ETW[0][2]),
                  (PROVIDER,252,{"LayerIndex":["1"], "VidPnSourceId":["0"], "hAllocation":["22"], "Enabled":["1"]}),
                  (PROVIDER,178,ETW[1][2]), (DXGI,56,{"Result":["0"]}), (PROVIDER,386,ETW[2][2])]
        with tempfile.TemporaryDirectory() as folder:
            xml = Path(folder)/"frame.xml"
            root = ET.Element("Events")
            for guid, event, payload in events:
                el = ET.SubElement(root, NS+"Event")
                s = ET.SubElement(el, NS+"System")
                ET.SubElement(s, NS+"Provider", Guid=guid)
                ET.SubElement(s, NS+"EventID").text = str(event)
                ET.SubElement(s, NS+"Execution", ProcessID="15", ThreadID="9")
                data = ET.SubElement(el, NS+"EventData")
                for key, values in payload.items():
                    for value in values:
                        ET.SubElement(data, NS+"Data", Name=key).text = value
            ET.ElementTree(root).write(xml)
            def links(**opts):
                return inspect(xml, 15, kd_text=LOG, callback=NOTIFY, owner=OWNER, **opts)["etw_to_qcdx"]
            self.assertFalse(links())
            self.assertFalse(links(output_queue_line=3))
            self.assertEqual(links(output_queue_line=4)[0]["qcdx_status"], "notify_returned")
            root[2].find('.//'+NS+'Data[@Name="LayerIndex"]').text = "0"
            ET.ElementTree(root).write(xml)
            self.assertFalse(links(output_queue_line=4))


if __name__ == "__main__":
    unittest.main()
