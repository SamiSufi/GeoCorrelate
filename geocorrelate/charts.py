import numpy as np
import plotly.graph_objects as go
from .engine import validate_picks, scan, sample_log
PALETTE=["#a1b9d2","#e5ba6e","#a3c7bf","#d6a46b","#c1b6d9","#d4b8a4","#a8be90"]
INK="#163246"
def layout(fig,height):
    fig.update_layout(template="plotly_white",height=height,margin=dict(l=55,r=25,t=60,b=35),
      paper_bgcolor="#ffffff",plot_bgcolor="#ffffff",font=dict(family="Arial, sans-serif",color=INK,size=12),showlegend=False)
    return fig

def section(wells,picks,flatten=None,coords=None,datum=False):
    f=go.Figure();n=len(wells)
    shifts=[]
    for i,w in enumerate(wells):
        shift=float(picks.loc[picks.Formation==flatten,w.name].iloc[0]) if flatten else (float(coords.loc[coords.Well==w.name,"Datum_elev_m"].iloc[0]) if datum else 0)
        shifts.append(shift if np.isfinite(shift) else 0)
    # Colored ribbons between adjacent log edges: interpreted picks, no interpolation beyond wells.
    for j in range(len(picks)-1):
        for i in range(n-1):
            a,b=wells[i:i+2];v=[picks.iloc[j][a.name],picks.iloc[j][b.name],picks.iloc[j+1][b.name],picks.iloc[j+1][a.name]]
            if not np.isfinite(v).all() or v[0]>=v[3] or v[1]>=v[2]:continue
            x=[i+0.36,i+1-0.36,i+1-0.36,i+0.36];y=[v[0]-shifts[i],v[1]-shifts[i+1],v[2]-shifts[i+1],v[3]-shifts[i]]
            f.add_trace(go.Scatter(x=x,y=y,fill="toself",fillcolor=PALETTE[j%len(PALETTE)],opacity=.45,line=dict(width=0),hoverinfo="skip",mode="lines"))
    for i,w in enumerate(wells):
        z=w.depth-shifts[i]
        # Both channels are clipped only for display. Hover retains measured values.
        gr=i-.36+.34*np.clip(w.gr,0,150)/150
        rt=i+.02+.34*(np.clip(np.log10(np.where(w.rt>0,w.rt,np.nan)),-1,3)+1)/4
        f.add_vrect(x0=i-.36,x1=i-.02,fillcolor="#f4f7f7",opacity=.8,line_width=1,line_color="#d5e1e7",layer="below")
        f.add_vrect(x0=i+.02,x1=i+.36,fillcolor="#f9f8f4",opacity=.8,line_width=1,line_color="#d5e1e7",layer="below")
        # Preserve gaps; limit rendered sample count.
        stride=max(1,len(z)//2500)
        for curve,label,col,values in [(gr,"GR (API)", "#26815e",w.gr),(rt,"RT (Ω m)","#ab6224",w.rt)]:
            f.add_trace(go.Scatter(x=curve[::stride],y=z[::stride],mode="lines",line=dict(color=col,width=1.35),customdata=np.stack([w.depth[::stride],values[::stride]],axis=-1),hovertemplate=f"{w.name}<br>MD %{{customdata[0]:.2f}} m<br>{label} %{{customdata[1]:.2f}}<extra></extra>",connectgaps=False))
        f.add_annotation(x=i,y=1.091,yref="paper",text=f"<b>{w.name}</b>",showarrow=False,font=dict(size=14,color=INK))
        f.add_annotation(x=i-.19,y=1.025,yref="paper",text="GR  0–150",showarrow=False,font=dict(size=10,color="#26815e"))
        f.add_annotation(x=i+.19,y=1.025,yref="paper",text="RT  0.1–1000",showarrow=False,font=dict(size=10,color="#ab6224"))
    for j,row in picks.iterrows():
        x=[];y=[]
        for i,w in enumerate(wells):
            v=row[w.name]
            if np.isfinite(v):
                x.extend([i-.36,i+.36]);y.extend([v-shifts[i],v-shifts[i]])
            else:x.extend([None]);y.extend([None])
        f.add_trace(go.Scatter(x=x,y=y,mode="lines+markers",line=dict(color="#607988",width=1.4,dash="dot"),marker=dict(size=5,color="#16748d"),hovertemplate=f"{row['Formation']}<br>%{{y:.2f}} m<extra></extra>",connectgaps=False))
        if np.isfinite(row[wells[0].name]):
            f.add_annotation(x=-.38,y=row[wells[0].name]-shifts[0],text=str(row.Formation),xanchor="right",showarrow=False,font=dict(size=10,color=INK),bgcolor="rgba(255,255,255,.85)")
    f.update_xaxes(range=[-.96,n-.55],showticklabels=False,showgrid=False,zeroline=False,fixedrange=True)
    f.update_yaxes(autorange="reversed",title="Relative depth (m)" if flatten else ("Depth below common datum (m)" if datum else "Measured depth (m)"),gridcolor="#dfe8ee",zeroline=False)
    return layout(f,580)

def fence(wells,picks,coords):
    """Curtains on the section path only. Coordinates are user-supplied local metres."""
    if validate_picks(picks,wells):raise ValueError("Complete and order all picks before building the fence.")
    xyz=coords.set_index("Well").loc[[w.name for w in wells]]
    x=xyz.Easting_m.to_numpy(float);y=xyz.Northing_m.to_numpy(float);e=xyz.Datum_elev_m.to_numpy(float)
    if not np.isfinite(np.r_[x,y,e]).all():raise ValueError("Coordinates and datum elevations must be finite.")
    if np.any(np.hypot(np.diff(x),np.diff(y))<1e-6):raise ValueError("Adjacent wells need distinct coordinates.")
    f=go.Figure();layers=[]
    for j in range(len(picks)-1):
        t=-picks.iloc[j][[w.name for w in wells]].to_numpy(float)+e
        b=-picks.iloc[j+1][[w.name for w in wells]].to_numpy(float)+e
        verts=np.column_stack([np.r_[x,x],np.r_[y,y],np.r_[t,b]])
        ii=[];jj=[];kk=[]
        for i in range(len(wells)-1):
            ii.extend([i,i+1]);jj.extend([i+1,i+len(wells)+1]);kk.extend([i+len(wells),i+len(wells)])
        f.add_trace(go.Mesh3d(x=verts[:,0],y=verts[:,1],z=verts[:,2],i=ii,j=jj,k=kk,color=PALETTE[j%len(PALETTE)],opacity=.85,name=str(picks.Formation.iloc[j]),hovertemplate=str(picks.Formation.iloc[j])+"<extra></extra>",flatshading=True,showlegend=True))
        layers.append(len(f.data)-1)
    for i,w in enumerate(wells):
        f.add_trace(go.Scatter3d(x=[x[i],x[i]],y=[y[i],y[i]],z=[e[i]-w.depth[-1],e[i]-w.depth[0]],mode="lines",line=dict(color="#28485d",width=5),showlegend=False,hoverinfo="skip"))
        f.add_trace(go.Scatter3d(x=[x[i]]*len(picks),y=[y[i]]*len(picks),z=e[i]-picks[w.name].to_numpy(float),mode="markers",marker=dict(size=4,color="#234d64"),text=picks.Formation,hovertemplate=w.name+" · %{text}<br>Elevation %{z:.1f} m<extra></extra>",showlegend=False))
        f.add_trace(go.Scatter3d(x=[x[i]],y=[y[i]],z=[e[i]-w.depth[0]+8],mode="text",text=[w.name],textfont=dict(size=13,color=INK),showlegend=False))
    frames=[]
    for n in range(len(layers)+1):
        frames.append(go.Frame(name=str(n),data=[go.Mesh3d(visible=(j<n)) for j in range(len(layers))],traces=layers))
    f.frames=frames
    f.update_layout(scene=dict(xaxis_title="Local easting (m)",yaxis_title="Local northing (m)",zaxis_title="Elevation (m)",aspectmode="manual",aspectratio=dict(x=2,y=.85,z=1.05),camera=dict(eye=dict(x=1.37,y=-2.15,z=.94))),legend=dict(orientation="h",y=1.03),updatemenus=[dict(type="buttons",x=0,y=1.14,direction="left",buttons=[dict(label="▶ Reveal formations",method="animate",args=[None,dict(frame=dict(duration=650,redraw=True),transition=dict(duration=0),fromcurrent=False)]),dict(label="Pause",method="animate",args=[[None],dict(mode="immediate",frame=dict(duration=0,redraw=False))])])])
    layout(f,590);f.update_layout(showlegend=True,margin=dict(l=15,r=35,t=85,b=35))
    return f

def evidence(ref,target,ref_depth,target_depth,expected,search,window):
    from plotly.subplots import make_subplots
    offsets=np.linspace(-window,window,101)
    a=sample_log(ref,ref_depth+offsets)
    b=sample_log(target,target_depth+offsets)
    centers,scores=scan(ref,target,ref_depth,expected,search,window)
    fig=make_subplots(rows=1,cols=2,subplot_titles=("GR around each pick","Search-window similarity"))
    fig.add_trace(go.Scatter(x=a,y=offsets,name=ref.name,line=dict(color="#176b87",width=2)),row=1,col=1)
    fig.add_trace(go.Scatter(x=b,y=offsets,name=target.name,line=dict(color="#c27a28",width=2)),row=1,col=1)
    fig.add_hline(y=0,line_dash="dot",line_color="#718799",row=1,col=1)
    fig.update_yaxes(autorange="reversed",title="Depth relative to pick (m)",row=1,col=1)
    fig.update_xaxes(title="Gamma ray (API)",row=1,col=1)
    fig.add_trace(go.Scatter(x=centers,y=scores,name="Similarity",line=dict(color="#176b87",width=2),showlegend=False),row=1,col=2)
    fig.add_vline(x=target_depth,line_color="#c27a28",line_dash="dash",row=1,col=2)
    fig.update_yaxes(range=[-1,1.03],title="Pearson r",row=1,col=2)
    fig.update_xaxes(title="Candidate MD (m)",row=1,col=2)
    layout(fig,370);fig.update_layout(showlegend=True,legend=dict(orientation="h",y=-.27),margin=dict(l=55,r=20,t=50,b=80))
    return fig
