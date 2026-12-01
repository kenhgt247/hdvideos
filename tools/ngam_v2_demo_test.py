import sys, unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'engine'))
from ngam_interaction import bowl_handoff,local_palm,bowl_image
class TestHandoff(unittest.TestCase):
    def test_support(self):
        for i in range(101):
            t=i/100
            s=bowl_handoff(t)
            old=(s['bowl'][0]-24,s['bowl'][1])
            boy=(s['bowl'][0]+24,s['bowl'][1])
            self.assertTrue(s['ong']==old or s['be']==boy)
            if .48<=t<=.60: self.assertEqual((s['ong'],s['be']),(old,boy))
    def test_coordinate(self):
        for flip in (False,True):
            for point in ((493,686),(552,657),(636,700)):
                x,y=local_palm(point,365,840,160,flip)
                if flip:x=420-x
                self.assertAlmostEqual(365+(x-210)*840/670,point[0],delta=1)
                self.assertAlmostEqual(160+(y-40)*840/670,point[1],delta=1)
    def test_prop(self):
        self.assertEqual(bowl_image().size,(126,76))
if __name__=='__main__':unittest.main()
