import unittest
import numpy as np
from geocorrelate.engine import *
from geocorrelate.demo import demo
from geocorrelate.charts import section,fence
class EngineTests(unittest.TestCase):
    def setUp(self):
        self.w,self.p,self.c=demo()
    def test_shift(self):
        x=np.arange(0,100,.25);y=np.sin(x*x/80)+.2*np.cos(x)
        a=Well("a",x,y,y);b=Well("b",x+8,y,y)
        r=suggest(a,b,40,40,15,7)
        self.assertAlmostEqual(r["depth_m"],48)
        self.assertAlmostEqual(r["similarity"],1)
    def test_flat(self):
        self.assertTrue(np.isnan(similarity(np.ones(30),np.ones(30))))
    def test_coverage(self):
        a=np.arange(30,dtype=float);b=a.copy();b[:10]=np.nan
        self.assertTrue(np.isnan(similarity(a,b)))
    def test_gap(self):
        x=np.arange(50,dtype=float);g=x.copy();g[10:25]=np.nan
        w=Well("a",x,g,g)
        self.assertTrue(np.isnan(sample_log(w,np.array([17.]))[0]))
        self.assertAlmostEqual(sample_log(w,np.array([25.]))[0],25)
    def test_crossing(self):
        p=self.p.copy();p.iloc[1,1]=p.iloc[0,1]-1
        self.assertTrue(validate_picks(p,self.w))
    def test_demo_matches(self):
        out,review=calculate_suggestions(self.w,self.p,45,10)
        strong=review[review.status=="Strong waveform match"]
        self.assertGreaterEqual(len(strong),6)
        for r in strong.itertuples():
            truth=self.p.loc[self.p.Formation==r.marker,r.well].iloc[0]
            self.assertLessEqual(abs(r.depth_m-truth),1.5)
        self.assertTrue((review.status=="Ambiguous").any())
    def test_figures(self):
        self.assertGreater(len(section(self.w,self.p).data),8)
        f=fence(self.w,self.p,self.c)
        self.assertEqual(len(f.frames),len(self.p))
    def test_las_import(self):
        las="~Version\nVERS. 2.0 :\nWRAP. NO :\n~Well\nSTRT.FT 1000 :\nSTOP.FT 1039 :\nSTEP.FT 1 :\nNULL. -999.25 :\n~Curve\nDEPT.FT :\nGR.API :\nRT.OHMM :\n~ASCII\n"+"\n".join(f"{1000+i} {50+i} 10" for i in range(40))
        well=read_las(las.encode(),"demo.las")
        self.assertAlmostEqual(well.depth[0],304.8)
        self.assertEqual(len(well.gr),40)
    def test_fence_rejects_crossing(self):
        self.p.iloc[1,1]=2000
        with self.assertRaises(ValueError):fence(self.w,self.p,self.c)
