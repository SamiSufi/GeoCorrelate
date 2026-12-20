import numpy as np
import plotly.graph_objects as go
from .engine import validate_picks, scan, sample_log
PALETTE=["#a1b9d2","#e5ba6e","#a3c7bf","#d6a46b","#c1b6d9","#d4b8a4","#a8be90"]
INK="#163246"
def layout(fig,height):
    fig.update_layout(template="plotly_white",height=height,margin=dict(l=55,r=25,t=60,b=35),
      paper_bgcolor="#ffffff",plot_bgcolor="#ffffff",font=dict(family="Arial, sans-serif",color=INK,size=12),showlegend=False)
    return fig

def interval_color(name,index):
    name=str(name).lower()
    if "shale" in name:return "#9eafb9"
    if "sand" in name:return "#ddbe86"
    if "lime" in name:return "#c6c2ab"
    return PALETTE[index%len(PALETTE)]

def section(wells,picks,flatten=None,coords=None,datum=False,gr_max=150,gr_fill=True,pick_labels=False):
    """Log panel with calibrated independent track scales and common display datum."""
    f=go.Figure();n=len(wells);shapes=[]
    shifts=[]
    for i,w in enumerate(wells):
        shift=float(picks.loc[picks.Formation==flatten,w.name].iloc[0]) if flatten else (float(coords.loc[coords.Well==w.name,"Datum_elev_m"].iloc[0]) if datum else 0)
        shifts.append(shift if np.isfinite(shift) else 0)
    zmin=min(float(w.depth[0]-shifts[i]) for i,w in enumerate(wells))
    zmax=max(float(w.depth[-1]-shifts[i]) for i,w in enumerate(wells))
    # Nice common-depth grid interval, with a finer secondary grid.
    span=max(zmax-zmin,1);v=span/10;power=10**np.floor(np.log10(v))
    step=float(next(x*power for x in (1,2,2.5,5,10) if x*power>=v))
    depth0=np.floor(zmin/step)*step;depth1=np.ceil(zmax/step)*step
    # Well-to-well ribbons show interpreted intervals only.
    for j in range(len(picks)-1):
        color=interval_color(picks.Formation.iloc[j],j)
        for i in range(n-1):
            a,b=wells[i:i+2];v=[picks.iloc[j][a.name],picks.iloc[j][b.name],picks.iloc[j+1][b.name],picks.iloc[j+1][a.name]]
            if not np.isfinite(v).all() or v[0]>=v[3] or v[1]>=v[2]:continue
            x=[i+.38,i+1-.38,i+1-.38,i+.38];y=[v[0]-shifts[i],v[1]-shifts[i+1],v[2]-shifts[i+1],v[3]-shifts[i]]
            f.add_trace(go.Scatter(x=x,y=y,fill="toself",fillcolor=color,opacity=.70,line=dict(width=0),hovertemplate=str(picks.Formation.iloc[j])+"<br>Interpreted interval<extra></extra>",mode="lines"))
    for i,w in enumerate(wells):
        z=w.depth-shifts[i]
        gleft=i-.38;gright=i-.035;rleft=i+.035;rright=i+.38
        gr=gleft+(gright-gleft)*np.clip(w.gr,0,gr_max)/gr_max
        rt=rleft+(rright-rleft)*(np.clip(np.log10(np.where(w.rt>0,w.rt,np.nan)),-1,3)+1)/4
        for left,right in [(gleft,gright),(rleft,rright)]:
            shapes.append(dict(type="rect",xref="x",yref="paper",x0=left,x1=right,y0=0,y1=1,fillcolor="#ffffff",opacity=1,line=dict(width=1,color="#c2d2db"),layer="below"))
        # Independent vertical track grids: GR linear, RT logarithmic.
        for frac in np.linspace(0,1,7):
            x=gleft+(gright-gleft)*frac;shapes.append(dict(type="line",xref="x",yref="paper",x0=x,x1=x,y0=0,y1=1,line=dict(color="#e1e8eb",width=.75),layer="below"))
        for decade in range(-1,3):
            for m in [1,2,5]:
                x=rleft+(rright-rleft)*(np.log10(m)+decade+1)/4
                shapes.append(dict(type="line",xref="x",yref="paper",x0=x,x1=x,y0=0,y1=1,line=dict(color="#d8e2e7" if m==1 else "#edf1f3",width=.85 if m==1 else .55),layer="below"))
        stride=max(1,len(z)//3000)
        if gr_fill:
            xx=gr[::stride];zz=z[::stride];ok=np.isfinite(xx)
            starts=np.flatnonzero(ok&~np.r_[False,ok[:-1]]);ends=np.flatnonzero(ok&~np.r_[ok[1:],False])+1
            for start,end in zip(starts,ends):
                if end-start<2:continue
                ys=zz[start:end];xs=xx[start:end]
                f.add_trace(go.Scatter(x=np.r_[gleft,xs,gleft],y=np.r_[ys[0],ys,ys[-1]],fill="toself",fillcolor="rgba(51,143,108,0.14)",line=dict(width=0),mode="lines",hoverinfo="skip"))
        # Preserve missing values, and show unclipped original curves in hover.
        for curve,label,col,values in [(gr,"GR (API)","#177b52",w.gr),(rt,"RT (Ω m)","#ad5d21",w.rt)]:
            f.add_trace(go.Scatter(x=curve[::stride],y=z[::stride],mode="lines",line=dict(color=col,width=1.45),customdata=np.stack([w.depth[::stride],values[::stride]],axis=-1),hovertemplate=f"{w.name}<br>MD %{{customdata[0]:.2f}} m<br>{label} %{{customdata[1]:.2f}}<extra></extra>",connectgaps=False))
        f.add_annotation(x=i,y=1.135,yref="paper",text=f"<b>{w.name}</b>",showarrow=False,font=dict(size=14,color=INK),bgcolor="#eaf2f6",bordercolor="#c9dbe4",borderpad=5)
        for x,label,col in [(gleft+(gright-gleft)/2,"<b>GR</b> · API","#177b52"),(rleft+(rright-rleft)/2,"<b>RT</b> · Ω m","#ad5d21")]:
            f.add_annotation(x=x,y=1.064,yref="paper",text=label,showarrow=False,font=dict(size=10,color=col))
        for x,val,anchor in [(gleft,"0","left"),((gleft+gright)/2,f"{gr_max/2:g}","center"),(gright,f"{gr_max:g}","right"),(rleft,"0.1","left"),((rleft+rright)/2,"10","center"),(rright,"1000","right")]:
            if n>5 and anchor=="center":continue
            f.add_annotation(x=x,y=1.015,yref="paper",text=val,xanchor=anchor,showarrow=False,font=dict(size=9,color="#536a79"))
    for j,row in picks.iterrows():
        x=[];y=[];cv=[];color=interval_color(row.Formation,j)
        for i,w in enumerate(wells):
            v=row[w.name]
            if np.isfinite(v):
                for xx in [i-.38,i+.38]:
                    x.append(xx);y.append(v-shifts[i]);cv.append([w.name,v])
                if pick_labels:
                    f.add_annotation(x=i+.38,y=v-shifts[i],text=f"{v:.1f}",showarrow=False,xanchor="left",font=dict(size=9,color="#365c73"),bgcolor="rgba(255,255,255,.9)")
            else:x.append(None);y.append(None);cv.append(["",None])
        f.add_trace(go.Scatter(x=x,y=y,mode="lines+markers",line=dict(color="#48677a",width=1.35,dash="dot"),marker=dict(size=5,color="#16748d",line=dict(color="white",width=.6)),customdata=cv,hovertemplate=str(row.Formation)+"<br>%{customdata[0]} · MD %{customdata[1]:.2f} m<br>Section depth %{y:.2f} m<extra></extra>",connectgaps=False))
        if np.isfinite(row[wells[0].name]):
            f.add_annotation(x=-.41,y=row[wells[0].name]-shifts[0],text=str(row.Formation),xanchor="right",showarrow=False,font=dict(size=10,color=INK),bgcolor=color,bordercolor="#ffffff",borderpad=3)
    f.update_xaxes(range=[-1.04,n-.53],showticklabels=False,showgrid=False,zeroline=False,fixedrange=True)
    f.update_yaxes(range=[depth1,depth0],title="Relative depth (m)" if flatten else ("Depth below common datum (m)" if datum else "Measured depth (m)"),tick0=depth0,dtick=step,gridcolor="#cfdde5",minor=dict(dtick=step/5,showgrid=True,gridcolor="#edf2f5"),showline=True,linecolor="#90a9b8",ticks="outside",ticklen=4,zeroline=False,tickformat=",.0f")
    layout(f,630)
    f.update_layout(shapes=shapes,margin=dict(l=68,r=28,t=88,b=25),plot_bgcolor="#edf3f6",hoverlabel=dict(bgcolor="white",font_size=12,font_color=INK))
    return f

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
