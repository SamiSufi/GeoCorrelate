import unittest
import json
from geocorrelate.demo import demo
from geocorrelate.scene import scene_data,render_scene
class SceneTests(unittest.TestCase):
    def test_exact_picks_and_coords(self):
        w,p,c=demo();d=scene_data(w,p,c,True)
        self.assertTrue(d['synthetic'])
        self.assertEqual(d['markers'],p.Formation.tolist())
        self.assertEqual(d['wells'][2]['picks'],p[w[2].name].tolist())
        self.assertEqual(d['wells'][1]['x'],c.Easting_m.iloc[1])
    def test_reject_invalid_geometry(self):
        w,p,c=demo();c.loc[1,['Easting_m','Northing_m']]=c.loc[0,['Easting_m','Northing_m']].values
        with self.assertRaises(ValueError):scene_data(w,p,c)
    def test_reject_crossing(self):
        w,p,c=demo();p.iloc[1,1]=2020
        with self.assertRaises(ValueError):scene_data(w,p,c)
    def test_payload_escapes_html(self):
        w,p,c=demo();p.loc[0,'Formation']='</script><script>alert(1)</script>'
        html=render_scene(w,p,c)
        self.assertNotIn('</script><script>alert(1)</script>',html)
        self.assertNotIn('%SCENE_DATA%',html)
        self.assertNotIn('%BUNDLE%',html)
        data=json.loads(html.split('<script id="data" type="application/json">')[1].split('</script>')[0])
        self.assertEqual(data['markers'][0],p.loc[0,'Formation'])
