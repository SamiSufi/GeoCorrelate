"""Reference-based local waveform matching; no inferred geological certainty."""
from dataclasses import dataclass
from pathlib import Path
import io
import numpy as np
import pandas as pd
import lasio

@dataclass
class Well:
    name: str
    depth: np.ndarray
    gr: np.ndarray
    rt: np.ndarray
    source: str = "LAS"
    qc_notes: tuple = ()

def read_las(data,filename):
    las=lasio.read(io.StringIO(data.decode("utf-8-sig",errors="replace")),ignore_header_errors=False)
    if len(las.curves)<2: raise ValueError("No log curves found")
    z=np.asarray(las.index,dtype=float)
    unit=las.curves[0].unit.strip().upper()
    if unit in ("FT","F","FEET"): z=z*.3048
    elif unit not in ("M","METRE","METER","METERS","METRES"): raise ValueError(f"Unsupported depth unit: {unit or 'missing'}")
    curves={c.mnemonic.upper():c for c in las.curves[1:]}
    notes=[]
    def select(names,kind,valid_units):
        for n in names:
            if n in curves:
                unit=str(curves[n].unit).strip().upper().replace(" ","").replace(".","").replace("-","")
                if unit not in valid_units:notes.append(f"{kind} unit '{curves[n].unit}' needs verification")
                return np.asarray(curves[n].data,dtype=float)
        notes.append(f"{kind} curve missing")
        return np.full(len(z),np.nan)
    gr=select(("GR","GRC","CGR","SGR","GAMMA","GAM","GR_ED"),"GR",{"API","GAPI"})
    rt=select(("RT","LLD","ILD","RESD","RDEP","AT90","RD","RES","RLA5"),"RT",{"OHMM","OHMMETER","OHMMETRE","ΩM"})
    if np.isfinite(gr).sum()<30:raise ValueError("At least 30 finite gamma-ray samples required (GR, GRC, CGR, SGR or GR_ED)")
    if len(z)>150000:raise ValueError("Maximum 150,000 samples per well")
    if np.sum(~np.isfinite(z)):notes.append("Non-finite depths removed")
    if len(np.unique(z[np.isfinite(z)]))!=np.isfinite(z).sum():notes.append("Duplicate depths consolidated by median")
    if np.any((gr<0)|(gr>1000)):notes.append("Out-of-range GR values masked")
    if np.any(rt<=0):notes.append("Non-positive resistivity masked")
    df=pd.DataFrame({"depth":z,"gr":gr,"rt":rt}).replace([np.inf,-np.inf],np.nan).dropna(subset=["depth"]).sort_values("depth")
    df.loc[(df.gr<0)|(df.gr>1000),"gr"]=np.nan
    df.loc[df.rt<=0,"rt"]=np.nan
    df=df.groupby("depth",as_index=False).median()
    if df.gr.notna().sum()<30:raise ValueError("Insufficient valid GR after quality checks")
    return Well(Path(filename).stem,df.depth.to_numpy(),df.gr.to_numpy(),df.rt.to_numpy(),qc_notes=tuple(notes))

def sample_log(well, points, curve="gr"):
    """Interpolate only across short gaps; no extrapolation across missing intervals."""
    x=well.depth;y=getattr(well,curve)
    valid=np.isfinite(x)&np.isfinite(y);x=x[valid];y=y[valid]
    if len(x)<2:return np.full_like(points,np.nan,dtype=float)
    result=np.interp(points,x,y,left=np.nan,right=np.nan)
    i=np.searchsorted(x,points,side="left")
    lo=np.clip(i-1,0,len(x)-1);hi=np.clip(i,0,len(x)-1)
    typical=np.median(np.diff(well.depth))
    gaps=(x[hi]-x[lo])>max(3*typical,2.0)
    exact=np.isclose(points,x[hi],atol=1e-7)
    result[gaps&~exact]=np.nan
    return result

def similarity(a,b,min_coverage=.8):
    ok=np.isfinite(a)&np.isfinite(b)
    if ok.mean()<min_coverage or ok.sum()<12:return np.nan
    a,b=a[ok],b[ok]
    if np.std(a)<1e-8 or np.std(b)<1e-8:return np.nan
    return float(np.corrcoef(a,b)[0,1])

def scan(ref,target,ref_pick,expected,search=35,window=10,step=.5):
    offsets=np.linspace(-window,window,max(25,int(2*window/step)+1))
    a=sample_log(ref,ref_pick+offsets)
    centers=expected+np.arange(-search,search+step/2,step)
    scores=np.array([similarity(a,sample_log(target,d+offsets)) for d in centers])
    return centers,scores

def suggest(ref,target,ref_pick,expected,search=35,window=10,step=.5):
    centers,scores=scan(ref,target,ref_pick,expected,search,window,step)
    if not np.isfinite(scores).any():
        return dict(depth_m=np.nan,similarity=np.nan,margin=np.nan,status="No usable window")
    i=int(np.nanargmax(scores));score=float(scores[i])
    distinct=scores[np.abs(centers-centers[i])>=max(3,window/2)]
    second=float(np.nanmax(distinct)) if np.isfinite(distinct).any() else np.nan
    gap=score-second if np.isfinite(second) else np.nan
    edge=i==0 or i==len(centers)-1
    status="Review"
    if score<.55:status="Weak match"
    elif edge:status="Search edge"
    elif not np.isfinite(gap) or gap<.08:status="Ambiguous"
    elif score>=.8:status="Strong waveform match"
    return dict(depth_m=float(centers[i]),similarity=score,margin=gap,status=status)

def validate_picks(picks,wells,allow_missing=False):
    faults=[]
    for w in wells:
        vals=pd.to_numeric(picks[w.name],errors="coerce").to_numpy(float)
        if (~np.isfinite(vals)).any() and not allow_missing:faults.append(f"{w.name}: missing picks")
        vals=vals[np.isfinite(vals)]
        if np.any(np.diff(vals)<=0):faults.append(f"{w.name}: picks cross or repeat")
        if np.any((vals<w.depth[0])|(vals>w.depth[-1])):faults.append(f"{w.name}: pick outside log coverage")
    return faults

def calculate_suggestions(wells,picks,search,window,offsets=None,reference=0):
    """Reference picks remain fixed; expected = reference depth + user offset."""
    ref=wells[reference];out=picks.copy();rows=[]
    offsets=offsets or {}
    for idx,row in picks.iterrows():
        for w in wells:
            if w.name==ref.name:continue
            if not np.isfinite(row[ref.name]):continue
            result=suggest(ref,w,row[ref.name],row[ref.name]+float(offsets.get(w.name,0)),search,window)
            # never silently replace a missing result with a plausible pick
            out.loc[idx,w.name]=result["depth_m"]
            rows.append(dict(marker=row["Formation"],well=w.name,**result))
    return out,pd.DataFrame(rows,columns=["marker","well","depth_m","similarity","margin","status"])
