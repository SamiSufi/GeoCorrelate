"""Data-driven, illustrative 3D fence renderer. No off-section geological inference."""
from pathlib import Path
import json
import numpy as np
from .engine import validate_picks
ASSETS=Path(__file__).parent/"visual"
def scene_data(wells,picks,coords,synthetic=False):
    if len(picks)<2:raise ValueError("At least two formation picks are required.")
    faults=validate_picks(picks,wells)
    if faults:raise ValueError("Complete and order all picks before building the fence.")
    c=coords.set_index("Well").loc[[w.name for w in wells]]
    x=c.Easting_m.to_numpy(float);y=c.Northing_m.to_numpy(float);e=c.Datum_elev_m.to_numpy(float)
    if not np.isfinite(np.r_[x,y,e]).all():raise ValueError("Coordinates and elevations must be finite.")
    if np.any(np.hypot(np.diff(x),np.diff(y))<1e-6):raise ValueError("Adjacent wells need distinct coordinates.")
    data=[]
    for i,w in enumerate(wells):
        p=picks[w.name].to_numpy(float)
        stride=max(1,len(w.depth)//400)
        logs=[[float(z),float(gr) if np.isfinite(gr) else None] for z,gr in zip(w.depth[::stride],w.gr[::stride]) if np.isfinite(z)]
        data.append(dict(name=str(w.name),x=float(x[i]),y=float(y[i]),datum=float(e[i]),top=float(w.depth[0]),base=float(w.depth[-1]),picks=p.tolist(),gr=logs))
    return dict(wells=data,markers=[str(x) for x in picks.Formation],synthetic=bool(synthetic))
def render_scene(wells,picks,coords,synthetic=False):
    d=json.dumps(scene_data(wells,picks,coords,synthetic),allow_nan=False).replace("<","\\u003c").replace(">","\\u003e").replace("&","\\u0026")
    return (ASSETS/"scene.html").read_text().replace("%SCENE_DATA%",d).replace("%BUNDLE%",(ASSETS/"bundle.b64").read_text())
