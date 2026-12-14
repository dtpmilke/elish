from dataclasses import replace
import unittest

from compositor import DWM, DXGI, DXGK, WIN, Row, correlate


class CompositorTests(unittest.TestCase):
    def setUp(self):
        self.rows = [
            Row(1,DXGI,42,3,4,dict(pIDXGISwapChain=5,Flags=0)),
            Row(2,WIN,201,3,4,dict(CompositionSurfaceLuid=0x1122334455,BindId=7,PresentCount=1)),
            Row(3,DXGK,178,3,4,dict(SubmitSequence=5,bPresent=1)),
            Row(4,DXGI,43,3,4,dict(Result=0)),
            Row(5,DWM,10,10,20,{}),
            Row(6,DWM,196,10,20,dict(luidSurface=0x1122334455,bindId=7,PresentCount=1)),
            Row(7,DWM,15,10,20,{}),
            Row(8,DXGK,178,10,20,dict(hContext=0x1000,SubmitSequence=90,bPresent=1)),
            Row(9,DWM,16,10,20,{}),
            Row(10,DWM,12,10,20,{})
        ]

    def report(self):
        return correlate(self.rows,3,5,5)

    def test_surface_and_same_frame(self):
        result = self.report()
        self.assertEqual(result['status'], 'dwm_scheduled_surface_update')
        self.assertEqual(result['dwm_updates'][0]['output_present_in_process_frame']['sequence'],90)

    def test_neighbor_frames(self):
        self.rows.pop(4)
        self.assertIsNone(self.report()['dwm_updates'][0]['output_present_in_process_frame'])
        self.rows[4] = replace(self.rows[4],values={**self.rows[4].values,'PresentCount':2})
        self.assertEqual(self.report()['status'],'dwm_surface_update_unobserved')

    def test_reuse(self):
        self.rows.append(replace(self.rows[1],ordinal=99))
        self.assertEqual(self.report()['status'],'win32k_surface_key_reused')

    def test_other_threads(self):
        self.rows[7] = replace(self.rows[7],tid=21)
        self.assertIsNone(self.report()['dwm_updates'][0]['output_present_in_process_frame'])
        self.rows[1] = replace(self.rows[1],tid=21)
        self.assertEqual(self.report()['status'],'win32k_surface_unobserved_or_ambiguous')

    def test_rejected_present(self):
        self.rows[3] = replace(self.rows[3],values=dict(Result=1))
        self.assertEqual(self.report()['status'],'app_scope_unresolved')


if __name__ == '__main__':
    unittest.main()
