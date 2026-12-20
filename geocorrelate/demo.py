"""Deterministic synthetic well sections with known marker depths."""
import numpy as np
import pandas as pd
from .engine import Well
NAMES=["GC-01","GC-02","GC-03","GC-04"]
FORMATIONS=["Upper shale","Sand A","Middle shale","Sand B","Basal shale"]
TRUE=np.array([[2070,2084,2098,2091],[2095,2110,2127,2117],[2133,2146,2168,2158],[2160,2178,2200,2187],[2204,2221,2245,2236]],float)
def demo():
    rng=np.random.default_rng(20)
    strat=np.arange(2000,2310,.25)
    shape=np.interp(strat,[2000,2070,2095,2133,2160,2204,2310],[78,110,35,115,38,109,85])
    # Alternating sharp GR signatures, small-scale correlated stratigraphic patterns.
    shape=np.where((strat>=2070)&(strat<2095),112,shape)
    shape=np.where((strat>=2095)&(strat<2133),38,shape)
    shape=np.where((strat>=2133)&(strat<2160),115,shape)
    shape=np.where((strat>=2160)&(strat<2204),42,shape)
    shape=np.where(strat>=2204,101,shape)
    shape+=8*np.sin((strat-2000)/2.9)+6*np.sin((strat-2000)/.92)
    wells=[]
    for i,name in enumerate(NAMES):
        z=np.arange(2030,2280,.5)
        warp=np.interp(z,np.r_[2000,TRUE[:,i],2310],np.r_[2000,TRUE[:,0],2310])
        gr=np.clip(np.interp(warp,strat,shape)+rng.normal(0,4,len(z)),5,160)
        rt=np.clip(10**(1.7-gr/79+rng.normal(0,.06,len(z))),.2,200)
        wells.append(Well(name,z,gr,rt,"Synthetic"))
    picks=pd.DataFrame(TRUE.copy(),columns=NAMES);picks.insert(0,"Formation",FORMATIONS)
    coords=pd.DataFrame({"Well":NAMES,"Easting_m":[0,780,1580,2400],"Northing_m":[0,180,-190,340],"Datum_elev_m":[0,0,0,0]})
    return wells,picks,coords
