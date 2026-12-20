"""Survey geometry and bounded exploratory mapping. Metres; azimuth clockwise from grid north."""
import numpy as np
import pandas as pd
import plotly.graph_objects as go
from .engine import validate_picks

SURVEY_COLS=["Well","MD_m","Inclination_deg","Azimuth_deg"]
COORD_COLS=["Well","Easting_m","Northing_m","Datum_elev_m"]

def validate_coords(coords,wells):
    if set(coords.columns)!=set(COORD_COLS) or coords.Well.duplicated().any() or set(coords.Well)!=set(w.name for w in wells):
        raise ValueError("Coordinates require one matching row per well and the template columns.")
    out=coords[COORD_COLS].copy()
    out[COORD_COLS[1:]]=out[COORD_COLS[1:]].apply(pd.to_numeric,errors="raise")
    if not np.isfinite(out[COORD_COLS[1:]].to_numpy()).all():raise ValueError("Coordinates must be finite.")
    return out

def survey_template(wells, deviated=False):
    rows=[]
    for i,w in enumerate(wells):
        end=float(w.depth[-1])
        if deviated and i%2:
            for md,inc in [(0,0),(end*.5,0),(end*.7,25),(end,25)]:
                rows.append([w.name,md,inc,65+20*i])
        else:rows.extend([[w.name,0,0,0],[w.name,end,0,0]])
    return pd.DataFrame(rows,columns=SURVEY_COLS)

class Trajectory:
    def __init__(self,stations,origin):
        self.md=stations.MD_m.to_numpy(float)
        inc=np.deg2rad(stations.Inclination_deg.to_numpy(float));az=np.deg2rad(stations.Azimuth_deg.to_numpy(float))
        self.u=np.column_stack((np.sin(inc)*np.sin(az),np.sin(inc)*np.cos(az),-np.cos(inc)))
        self.origin=np.asarray(origin,float)
        self.angle=np.arccos(np.clip(np.sum(self.u[:-1]*self.u[1:],axis=1),-1,1))
        if np.any(self.angle>=np.pi-1e-7):raise ValueError("Antiparallel survey stations are undefined.")
        rf=np.ones_like(self.angle);ok=self.angle>1e-7
        rf[ok]=2*np.tan(self.angle[ok]/2)/self.angle[ok]
        delta=np.diff(self.md)[:,None]*(self.u[:-1]+self.u[1:])*rf[:,None]/2
        self.xyz=np.vstack([self.origin,self.origin+np.cumsum(delta,axis=0)])
    def at(self,md):
        q=np.atleast_1d(np.asarray(md,float))
        if not np.isfinite(q).all() or np.any(q<self.md[0]-1e-7) or np.any(q>self.md[-1]+1e-7):raise ValueError("MD outside survey coverage; extrapolation disabled.")
        i=np.clip(np.searchsorted(self.md,q,side='right')-1,0,len(self.md)-2)
        length=q-self.md[i];fraction=length/(self.md[i+1]-self.md[i]);theta=self.angle[i];part=fraction*theta
        direction=self.u[i].copy();ok=theta>1e-7
        direction[ok]=(np.sin(theta[ok]-part[ok])[:,None]*self.u[i[ok]]+np.sin(part[ok])[:,None]*self.u[i[ok]+1])/np.sin(theta[ok])[:,None]
        rf=np.ones_like(part);ok=part>1e-7;rf[ok]=2*np.tan(part[ok]/2)/part[ok]
        return self.xyz[i]+length[:,None]*(self.u[i]+direction)*rf[:,None]/2

def trajectories(survey,wells,coords):
    if set(survey.columns)!=set(SURVEY_COLS):raise ValueError("Use the exact directional survey template columns.")
    if set(survey.Well)!=set(w.name for w in wells):raise ValueError("Survey must cover every loaded well.")
    c=validate_coords(coords,wells).set_index("Well")
    result={}
    for w in wells:
        s=survey.loc[survey.Well==w.name,SURVEY_COLS].copy()
        s[SURVEY_COLS[1:]]=s[SURVEY_COLS[1:]].apply(pd.to_numeric,errors="raise")
        s=s.sort_values("MD_m")
        if len(s)<2 or len(s)>20000 or not np.isfinite(s[SURVEY_COLS[1:]].to_numpy()).all():raise ValueError(f"{w.name}: invalid survey stations.")
        if not np.isclose(s.MD_m.iloc[0],0,atol=1e-8) or np.any(np.diff(s.MD_m)<=0) or s.MD_m.iloc[-1]<w.depth[-1] or w.depth[0]<0:raise ValueError(f"{w.name}: survey must start at MD 0, increase uniquely, and cover logged MD.")
        if not s.Inclination_deg.between(0,180).all() or not s.Azimuth_deg.between(0,360,inclusive="left").all():raise ValueError(f"{w.name}: inclination 0–180°, azimuth 0–<360° required.")
        result[w.name]=Trajectory(s,c.loc[w.name,COORD_COLS[1:]].to_numpy(float))
    return result

def sample_points(wells,picks,coords,formation,base=None,paths=None):
    if base is not None and paths is not None:raise ValueError("Vertical thickness mapping requires confirmed vertical wells; deviated picks are at different XY locations.")
    issues=validate_picks(picks,wells,allow_missing=True)
    if issues:raise ValueError("; ".join(issues))
    c=validate_coords(coords,wells).set_index("Well")
    rows=[]
    for w in wells:
        a=float(picks.loc[picks.Formation==formation,w.name].iloc[0])
        b=float(picks.loc[picks.Formation==base,w.name].iloc[0]) if base is not None else np.nan
        if not np.isfinite(a) or (base is not None and not np.isfinite(b)):continue
        x,y,e=c.loc[w.name,COORD_COLS[1:]].to_numpy(float)
        if paths is not None:x,y,z=paths[w.name].at([a])[0]
        else:z=e-a
        value=b-a if base is not None else z
        if base is not None and value<=0:raise ValueError("Base must lie below top.")
        rows.append([w.name,x,y,value])
    return pd.DataFrame(rows,columns=["Well","Easting_m","Northing_m","Value_m"])

def hull(points):
    pts=sorted(map(tuple,np.unique(points,axis=0)))
    def cross(o,a,b):return (a[0]-o[0])*(b[1]-o[1])-(a[1]-o[1])*(b[0]-o[0])
    def half(p):
        h=[]
        for v in p:
            while len(h)>=2 and cross(h[-2],h[-1],v)<=0:h.pop()
            h.append(v)
        return h
    return np.array(half(pts)[:-1]+half(pts[::-1])[:-1])

def idw(xy,values,q,power=2):
    d=np.linalg.norm(q[:,None,:]-xy[None,:,:],axis=2)
    weight=1/np.maximum(d,1e-8)**power
    est=(weight@values)/weight.sum(axis=1)
    exact=d.min(axis=1)<1e-8
    est[exact]=values[d[exact].argmin(axis=1)]
    return est,d.min(axis=1)

def map_grid(samples,power=2,resolution=85):
    xy=samples[["Easting_m","Northing_m"]].to_numpy(float);v=samples.Value_m.to_numpy(float)
    if len(xy)<3 or len(np.unique(xy,axis=0))!=len(xy):raise ValueError("Need at least three distinct pick intersections.")
    h=hull(xy)
    if len(h)<3:raise ValueError("Need non-collinear intersections for a 2D map.")
    x=np.linspace(xy[:,0].min(),xy[:,0].max(),resolution);y=np.linspace(xy[:,1].min(),xy[:,1].max(),resolution)
    xx,yy=np.meshgrid(x,y);q=np.column_stack([xx.ravel(),yy.ravel()])
    inside=np.ones(len(q),bool)
    for a,b in zip(h,np.roll(h,-1,axis=0)):
        d=b-a;rel=q-a;inside&=(d[0]*rel[:,1]-d[1]*rel[:,0])>=-1e-7
    z,dist=idw(xy,v,q,power);z[~inside]=np.nan;dist[~inside]=np.nan
    residual=[]
    for i in range(len(v)):
        keep=np.arange(len(v))!=i
        estimate=idw(xy[keep],v[keep],xy[[i]],power)[0][0]
        residual.append(v[i]-estimate)
    return x,y,z.reshape(xx.shape),dist.reshape(xx.shape),np.array(residual),h

def map_figure(samples,grid,title,support=False):
    x,y,z,d,_,h=grid;v=d if support else z
    label="Nearest observation (m)" if support else title+" (m)"
    f=go.Figure(go.Contour(x=x,y=y,z=v,colorscale="YlOrRd" if support else "Viridis",ncontours=12,contours=dict(showlabels=True,labelfont=dict(size=10)),colorbar=dict(title=label),connectgaps=False,hovertemplate="E %{x:.1f} m<br>N %{y:.1f} m<br>%{z:.1f} m<extra></extra>"))
    f.add_trace(go.Scatter(x=np.r_[h[:,0],h[0,0]],y=np.r_[h[:,1],h[0,1]],mode="lines",line=dict(color="#435e70",dash="dash"),hoverinfo="skip",showlegend=False))
    f.add_trace(go.Scatter(x=samples.Easting_m,y=samples.Northing_m,text=samples.Well,customdata=samples.Value_m,mode="markers+text",textposition="top center",marker=dict(size=10,color="#fff",line=dict(color="#153f54",width=2)),hovertemplate="%{text}<br>E %{x:.1f}<br>N %{y:.1f}<br>Observed %{customdata:.1f} m<extra></extra>",showlegend=False))
    f.update_layout(template="plotly_white",height=520,margin=dict(l=55,r=20,t=30,b=50),xaxis_title="Easting (m)",yaxis_title="Northing (m)",yaxis=dict(scaleanchor="x",scaleratio=1),plot_bgcolor="#f1f5f7")
    return f

def trajectory_figure(wells,picks,paths):
    f=go.Figure()
    for w in wells:
        md=np.unique(np.r_[np.linspace(0,w.depth[-1],500),paths[w.name].md[paths[w.name].md<=w.depth[-1]]])
        xyz=paths[w.name].at(md)
        f.add_trace(go.Scatter3d(x=xyz[:,0],y=xyz[:,1],z=xyz[:,2],customdata=md,mode="lines",name=w.name,line=dict(width=6),hovertemplate=w.name+"<br>MD %{customdata:.1f} m<br>Elevation %{z:.1f} m<extra></extra>"))
        valid=picks[w.name].notna();p=picks.loc[valid,w.name].to_numpy(float)
        if len(p):
            pts=paths[w.name].at(p)
            f.add_trace(go.Scatter3d(x=pts[:,0],y=pts[:,1],z=pts[:,2],customdata=p,text=picks.loc[valid,"Formation"],mode="markers",marker=dict(size=5,color="#194e64"),showlegend=False,hovertemplate=w.name+" · %{text}<br>MD %{customdata:.1f} m<br>Elevation %{z:.1f} m<extra></extra>"))
    f.update_layout(template="plotly_white",height=650,margin=dict(l=0,r=0,t=10,b=0),scene=dict(xaxis_title="Easting (m)",yaxis_title="Northing (m)",zaxis_title="Elevation (m)",aspectmode="data"),legend=dict(orientation="h"))
    return f
