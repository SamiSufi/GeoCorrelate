import unittest
import numpy as np
import pandas as pd
from geocorrelate.demo import demo
from geocorrelate.spatial import *
from geocorrelate.scene import scene_data

class SpatialTests(unittest.TestCase):
    def test_vertical(self):
        w,p,c=demo();paths=trajectories(survey_template(w),w,c)
        self.assertTrue(np.allclose(paths[w[0].name].at([100,200]),[[0,0,-100],[0,0,-200]]))
    def test_quarter_circle(self):
        s=pd.DataFrame([["A",0,0,90],["A",100,90,90]],columns=SURVEY_COLS)
        t=Trajectory(s,[0,0,0]);r=200/np.pi
        self.assertTrue(np.allclose(t.at([100]),[[r,0,-r]]))
        self.assertTrue(np.allclose(t.at([50]),[[r*(1-np.cos(np.pi/4)),0,-r*np.sin(np.pi/4)]]))
    def test_no_extrapolation(self):
        w,p,c=demo();paths=trajectories(survey_template(w),w,c)
        with self.assertRaises(ValueError):paths[w[0].name].at([9999])
    def test_incomplete_survey(self):
        w,p,c=demo();s=survey_template(w)
        with self.assertRaises(ValueError):trajectories(s.iloc[:-1],w,c)
    def test_idw_exact_and_mask(self):
        w,p,c=demo();samples=sample_points(w,p,c,p.Formation.iloc[0]);grid=map_grid(samples)
        self.assertTrue(np.isnan(grid[2]).any());self.assertTrue(np.isfinite(grid[2]).any())
        xy=samples[["Easting_m","Northing_m"]].to_numpy();v=samples.Value_m.to_numpy()
        self.assertTrue(np.allclose(idw(xy,v,xy)[0],v))
        self.assertEqual(len(grid[4]),len(w))
        self.assertIsNotNone(map_figure(samples,grid,"Structure"))
    def test_thickness_and_deviation(self):
        w,p,c=demo();samples=sample_points(w,p,c,p.Formation.iloc[0],p.Formation.iloc[1])
        self.assertTrue(np.allclose(samples.Value_m,p.iloc[1,1:].astype(float)-p.iloc[0,1:].astype(float)))
        paths=trajectories(survey_template(w,True),w,c)
        with self.assertRaises(ValueError):sample_points(w,p,c,p.Formation.iloc[0],p.Formation.iloc[1],paths)
        d=scene_data(w,p,c,True,paths)
        self.assertIn("path",d["wells"][1])
        self.assertNotAlmostEqual(d["wells"][1]["path"][0][1],c.Easting_m.iloc[1])
        self.assertIsNotNone(trajectory_figure(w,p,paths))
    def test_collinear(self):
        w,p,c=demo();c.Northing_m=0
        with self.assertRaises(ValueError):map_grid(sample_points(w,p,c,p.Formation.iloc[0]))
