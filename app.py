from pathlib import Path
import hashlib
import importlib
import inspect
import io
import zipfile
import html
import numpy as np
import pandas as pd
import streamlit as st
import streamlit.components.v1 as components
# Streamlit can retain imported modules across a GitHub hot deployment.
# Refresh stale v0.3 modules without discarding the user's session data.
from geocorrelate import scene as scene_module, engine as engine_module
if "paths" not in inspect.signature(scene_module.render_scene).parameters:
    importlib.invalidate_caches()
    scene_module=importlib.reload(scene_module)
if "qc_notes" not in getattr(engine_module.Well,"__dataclass_fields__",{}):
    importlib.invalidate_caches()
    engine_module=importlib.reload(engine_module)
render_scene=scene_module.render_scene
read_las=engine_module.read_las
calculate_suggestions=engine_module.calculate_suggestions
validate_picks=engine_module.validate_picks
from geocorrelate.demo import demo
from geocorrelate.charts import section, fence, evidence
from geocorrelate.spatial import (validate_coords, survey_template, trajectories, sample_points, map_grid, map_figure, trajectory_figure, SURVEY_COLS)
ROOT=Path(__file__).parent
st.set_page_config(page_title="GeoCorrelate | Stratigraphic interpretation",page_icon="◈",layout="wide",initial_sidebar_state="collapsed")
st.markdown("""<style>
.block-container{max-width:1560px;padding-top:3.8rem;padding-bottom:1.5rem}
.brand{display:flex;align-items:center;gap:13px;margin:0 0 11px}.mark{width:44px;height:44px;background:#176b87;color:white;display:grid;place-items:center;border-radius:10px;font-size:27px}.brand h1{font-size:27px;letter-spacing:-.8px;margin:0;padding:0;line-height:1.1}.sub{color:#61798a;font-size:12px;margin-top:5px}
[data-testid="stMetric"]{background:#fff;border:1px solid #d8e4ea;border-radius:10px;padding:12px 15px}
[data-testid="stMetricValue"]{font-size:28px;font-variant-numeric:tabular-nums}
[data-testid="stPlotlyChart"]{border:1px solid #dce6ec;border-radius:10px;overflow:hidden;background:white}
[data-testid="stRadio"] [role="radiogroup"]{gap:10px;padding:5px;background:#e7eef2;border-radius:9px;width:fit-content}
[data-testid="stRadio"] [role="radiogroup"] label{padding:7px 13px;border-radius:7px}
[data-testid="stRadio"] [role="radiogroup"] label:has(input:checked){background:white;color:#14667e;font-weight:650}
[data-testid="stRadio"] [role="radiogroup"] label:focus-within{outline:2px solid #177c98}
</style><div class="brand"><div class="mark">◈</div><div><h1>GeoCorrelate</h1><div class="sub">Stratigraphic interpretation · Multi-well workspace</div></div></div>""",unsafe_allow_html=True)
if "wells" not in st.session_state:
    st.session_state.wells,st.session_state.picks,st.session_state.coords=demo()
    st.session_state.demo=True
    st.session_state.revision=0
    st.session_state.suggestions=None
    st.session_state.proposed=None
    st.session_state.suggestion_ref=None
if "survey" not in st.session_state:st.session_state.survey=None
def load_demo():
    st.session_state.wells,st.session_state.picks,st.session_state.coords=demo()
    st.session_state.demo=True;st.session_state.survey=None;clear_suggestions();st.session_state.revision+=1
def clear_suggestions():
    st.session_state.suggestions=None;st.session_state.proposed=None;st.session_state.suggestion_ref=None
def import_wells(files):
    if not 2<=len(files)<=8:raise ValueError("Upload 2–8 LAS files.")
    ws=[read_las(f.getvalue(),f.name) for f in files]
    if len(set(w.name for w in ws))!=len(ws):raise ValueError("Use unique filenames.")
    first=ws[0];p=pd.DataFrame({"Formation":["Marker 1","Marker 2","Marker 3"]})
    for i,w in enumerate(ws):p[w.name]=np.nan
    st.session_state.wells=ws;st.session_state.picks=p
    st.session_state.coords=pd.DataFrame({"Well":[w.name for w in ws],"Easting_m":np.arange(len(ws))*1000.,"Northing_m":0.,"Datum_elev_m":0.})
    st.session_state.demo=False;st.session_state.survey=None;clear_suggestions();st.session_state.revision+=1
wells=st.session_state.wells;picks=st.session_state.picks;coords=st.session_state.coords
survey=st.session_state.survey
paths=trajectories(survey,wells,coords) if survey is not None else None
page=st.radio("Workspace",["Correlation","3D fence","Maps","Data & QC","Method"],horizontal=True,label_visibility="collapsed")
st.caption(("Synthetic demonstration" if st.session_state.demo else "Imported dataset")+f" · {len(wells)} wells · "+("Directional surveys loaded" if paths else "Vertical-well mode")+" · metres")
def plot(fig,key):
    st.plotly_chart(fig,key=key,width="stretch",theme=None,config={"displaylogo":False,"scrollZoom":True,"toImageButtonOptions":{"format":"png","scale":2,"filename":"geocorrelate"}})

if page=="Correlation":
    c1,c2,c3,c4=st.columns([1,1,1,1])
    faults=validate_picks(picks,wells)
    c1.metric("Wells",len(wells));c2.metric("Formation markers",len(picks));c3.metric("Interpretation picks",int(picks[[w.name for w in wells]].notna().sum().sum()))
    c4.metric("Pick QC","Review" if faults else "Ordered")
    tools,view=st.columns([1,4.1],gap="medium")
    with tools,st.container(border=True):
        st.subheader("Correlation setup")
        ref=st.selectbox("Reference well",[w.name for w in wells])
        window=st.slider("Waveform half-window (m)",4,25,10)
        search=st.slider("Search radius (m)",5,100,45,step=5)
        with st.expander("Expected depth offsets"):
            offsets={w.name:st.number_input(f"{w.name} offset (m)",value=0.,step=5.) for w in wells if w.name!=ref}
        go=st.button("Find matching markers",type="primary",width="stretch")
        if st.session_state.suggestions is not None:
            st.success(f"{len(st.session_state.suggestions)} candidates ready. Open Suggested picks to review.")
        st.divider()
        datum=st.radio("Section datum",["Measured depth","Flatten on marker","Common elevation"])
        flatten=st.selectbox("Flatten on",picks.Formation.tolist()) if datum=="Flatten on marker" else None
        if flatten and picks.loc[picks.Formation==flatten,[w.name for w in wells]].isna().any(axis=None):
            st.warning("Complete this marker in all wells before flattening.");flatten=None
        use_elev=False
        if datum=="Common elevation":
            use_elev=st.checkbox("All wells vertical; elevations verified",value=st.session_state.demo and paths is None,disabled=paths is not None)
            if not use_elev:st.caption("Showing MD until confirmed; directional geometry is available in 3D and Maps.")
        with st.expander("Track appearance"):
            gr_max=st.selectbox("GR full-scale (API)",[100,150,200,250],index=1)
            gr_fill=st.checkbox("Shade GR track",value=True)
            pick_labels=st.checkbox("Display pick MD values",value=False)
        with st.expander("Section well sequence"):
            chosen=st.multiselect("Select wells in section order",[w.name for w in wells],default=[w.name for w in wells])
            display_wells=[next(w for w in wells if w.name==name) for name in chosen] if len(chosen)>=2 else wells
            if len(chosen)<2:st.caption("Select at least two wells; showing all for now.")
        st.caption("GR waveform similarity guides interpretation. Review changes at each well.")
    if go:
        with st.spinner("Matching reference windows across wells…"):
            try:
                proposed,results=calculate_suggestions(wells,picks,search,window,offsets,reference=[w.name for w in wells].index(ref))
                if results.empty:raise ValueError("Enter at least one valid reference marker before matching.")
                st.session_state.proposed=proposed;st.session_state.suggestions=results;st.session_state.suggestion_ref=ref;st.session_state.match_settings=(search,window,offsets);st.session_state.revision+=1
            except (ValueError, IndexError) as e:st.error(str(e))
    with view:
        tab1,tab2=st.tabs(["Correlation panel","Suggested picks"])
        with tab1:
            st.markdown("##### Well-log section")
            plot(section(display_wells,picks,flatten,coords,use_elev,gr_max,gr_fill,pick_labels),"section")
            st.caption("Equal well spacing · GR linear scale and RT log scale · shading denotes GR amplitude, not lithology · hover logs and ties for original values.")
        with tab2:
            if st.session_state.proposed is None:st.info("Run Find matching markers to review candidates.")
            else:
                r=st.session_state.suggestions
                st.caption(f"Reference: {st.session_state.suggestion_ref} · similarity is normalized GR correlation, not geological confidence.")
                review=r.round(3).copy()
                review.insert(0,"Use",False)
                review=st.data_editor(review,hide_index=True,width="stretch",key=f"review_{st.session_state.revision}",disabled=list(r.columns),column_config={"Use":st.column_config.CheckboxColumn("Use")})
                candidate=picks.copy()
                for idx,row in review.iterrows():
                    if row.Use and np.isfinite(r.loc[idx,"depth_m"]):
                        candidate.loc[candidate.Formation==row.marker,row.well]=r.loc[idx,"depth_m"]
                issues=validate_picks(candidate,wells,allow_missing=True)
                for issue in issues:st.warning(issue)
                plot(section(wells,candidate,flatten,coords,use_elev,gr_max,gr_fill,pick_labels),"candidates")
                st.caption("Select candidates after review; unselected working picks are unchanged. No picks are preselected.")
                if st.button("Apply selected candidates",disabled=bool(issues) or not review.Use.any(),type="primary",key="apply"):
                    st.session_state.picks=candidate.copy();st.session_state.revision+=1;clear_suggestions();st.rerun()
                if len(r):
                    st.markdown("##### Examine candidate waveform")
                    labels=[f"{row.marker} · {row.well} · {row.status}" for row in r.itertuples()]
                    which=st.selectbox("Candidate",range(len(labels)),format_func=lambda i:labels[i])
                    row=r.iloc[which]
                    refname=st.session_state.suggestion_ref
                    if np.isfinite(row.depth_m):
                        rw=next(w for w in wells if w.name==refname)
                        tw=next(w for w in wells if w.name==row.well)
                        rd=float(picks.loc[picks.Formation==row.marker,refname].iloc[0])
                        radius,half,offs=st.session_state.match_settings
                        plot(evidence(rw,tw,rd,float(row.depth_m),rd+offs.get(tw.name,0),radius,half),"evidence")
                    else:st.caption("No valid waveform window was found for this candidate.")
                st.download_button("Export candidate review",r.to_csv(index=False),"candidate_review.csv","text/csv")
    st.subheader("Formation picks")
    a,b=st.columns([5,1])
    with a:
        edited=st.data_editor(picks,key=f"picks_{st.session_state.revision}",hide_index=True,num_rows="dynamic",width="stretch",column_config={w.name:st.column_config.NumberColumn(w.name+" · MD (m)",format="%.2f",step=.5) for w in wells})
    with b:
        st.write(" ")
        if st.button("Save picks",width="stretch",type="primary"):
            e=edited.copy()
            if e.empty or e.Formation.isna().any() or e.Formation.astype(str).str.strip().eq("").any() or e.Formation.duplicated().any():st.error("Use unique formation names.")
            else:
                st.session_state.picks=e;st.session_state.revision+=1;clear_suggestions();st.rerun()
    for issue in faults:st.warning(issue)
    st.download_button("Export working picks CSV",picks.to_csv(index=False),"formation_picks.csv","text/csv")
elif page=="3D fence":
    c1,c2=st.columns([1,3.4],gap="medium")
    with c1,st.container(border=True):
        st.subheader("Section geometry")
        confirmed=st.checkbox("Coordinates, datum and "+("survey reference verified" if paths else "vertical-well assumption verified"),value=st.session_state.demo,key=f"geom_verified_{st.session_state.revision}")
        st.caption("Survey geometry uses minimum curvature. Without surveys, only confirmed vertical wells are supported.")
        if st.session_state.demo:st.caption("Demo local coordinates are synthetic.")
        viz=st.radio("Display",["Textured 3D","Trajectory view"] if paths else ["Textured 3D","Technical plot"])
        st.write("Use **Play reveal** to build the fence one interval at a time. Click a formation in the legend to isolate it.")
        st.caption("Adjust vertical exaggeration and turn on GR traces in the viewer. The fence connects interpreted picks; no reservoir volume is inferred.")
    with c2:
        if confirmed:
            try:
                if viz=="Textured 3D":
                    if paths is None:
                        # Positional signature shared by v0.3 and v0.4.
                        scene_html=render_scene(wells,picks,coords,st.session_state.demo)
                    elif "paths" in inspect.signature(render_scene).parameters:
                        scene_html=render_scene(wells,picks,coords,st.session_state.demo,paths=paths)
                    else:
                        raise ValueError("The renderer is updating. Select Trajectory view or reboot the app to load survey-backed textures.")
                    components.html(scene_html,height=810,scrolling=True)
                elif paths:plot(trajectory_figure(wells,picks,paths),"trajectory")
                else:plot(fence(wells,picks,coords),"fence")
            except ValueError as e:st.warning(str(e))
        else:st.info("Verify survey or vertical-well assumption and section geometry in Data & QC before showing the depth fence.")
    st.dataframe(coords,hide_index=True,width="stretch")
elif page=="Maps":
    st.subheader("Formation maps")
    settings,canvas=st.columns([1,3.5],gap="medium")
    with settings,st.container(border=True):
        verified=st.checkbox("Geometry and common coordinate reference verified",value=st.session_state.demo,key=f"map_verified_{st.session_state.revision}")
        mode=st.radio("Map property",["Structure elevation","Vertical interval thickness"],index=0)
        top=st.selectbox("Top / horizon",picks.Formation.tolist())
        lower=picks.Formation.tolist()[picks.Formation.tolist().index(top)+1:]
        base=st.selectbox("Base",lower) if mode=="Vertical interval thickness" and lower else None
        power=st.slider("IDW distance exponent",1.,4.,2.,.5)
        st.caption("Contour interpolation stays inside the convex hull of valid intersections. No extrapolation beyond the sampled area.")
    with canvas:
        if not verified:st.info("Verify the coordinate system, elevation datum and trajectory geometry first.")
        elif paths is not None and mode=="Vertical interval thickness":st.info("Thickness is disabled for directional surveys: top and base may be at different XY locations. Use a validated vertical-well dataset.")
        elif mode=="Vertical interval thickness" and base is None:st.info("Select a top with a deeper base marker.")
        else:
            try:
                samples=sample_points(wells,picks,coords,top,base,paths)
                grid=map_grid(samples,power)
                values=samples.Value_m
                a,b,c=st.columns(3);a.metric("Control points",len(samples));b.metric("Observed min",f"{values.min():.1f} m");c.metric("Observed max",f"{values.max():.1f} m")
                m1,m2=st.tabs(["Contour map","Data support"])
                with m1:plot(map_figure(samples,grid,mode),"map_property")
                with m2:
                    plot(map_figure(samples,grid,mode,True),"map_support")
                    residual=grid[4]
                    st.metric("Leave-one-out RMSE",f"{np.sqrt(np.mean(residual**2)):.2f} m")
                    st.caption("Nearest observation distance and leave-one-out residuals are coverage/error diagnostics, not statistical uncertainty bounds. Held-out predictions may extrapolate.")
                    st.dataframe(samples.assign(LOO_residual_m=residual).round(2),hide_index=True)
                st.download_button("Export control points and residuals",samples.assign(LOO_residual_m=grid[4]).to_csv(index=False),"map_control_points.csv","text/csv")
                xx,yy=np.meshgrid(grid[0],grid[1])
                export=pd.DataFrame({"Easting_m":xx.ravel(),"Northing_m":yy.ravel(),"Estimate_m":grid[2].ravel(),"Nearest_control_m":grid[3].ravel()}).dropna()
                st.download_button("Export bounded map grid",export.to_csv(index=False),"map_grid.csv","text/csv")
                st.caption("Exploratory IDW contours only; no fault barriers, dip correction, seismic constraints or reserve estimates.")
            except ValueError as e:st.warning(str(e))
elif page=="Data & QC":
    a,b=st.columns([1.2,2.5])
    with a,st.container(border=True):
        st.subheader("Load LAS wells")
        files=st.file_uploader("2–8 LAS files",type=["las"],accept_multiple_files=True)
        if st.button("Open dataset",disabled=not files,type="primary"):
            try:import_wells(files);st.rerun()
            except Exception as e:st.error(f"Import failed: {e}")
        st.button("Restore demo wells",on_click=load_demo)
        st.caption("Import clears working picks; enter or import interpreted formation markers. Export existing picks first. Files are processed in the application session.")
    with b:
        st.subheader("Log quality")
        rows=[]
        for w in wells:
            spacing=np.diff(w.depth);median=np.median(spacing)
            notes=getattr(w,"qc_notes",() if st.session_state.demo else ("Reload LAS to refresh unit QC metadata",))
            rows.append({"Well":w.name,"Source":w.source,"Samples":len(w.depth),"Top MD (m)":w.depth[0],"Base MD (m)":w.depth[-1],"GR coverage %":100*np.isfinite(w.gr).mean(),"RT coverage %":100*np.isfinite(w.rt).mean(),"Median step (m)":median,"Depth gaps":int(np.sum(spacing>max(3*median,2))),"QC notes":"; ".join(notes),"QC":"Review" if notes or np.isfinite(w.gr).mean()<.9 or np.isfinite(w.rt).mean()<.9 or np.any(spacing>max(3*median,2)) else "Screened"})
        st.dataframe(pd.DataFrame(rows).round(2),hide_index=True,width="stretch")
        st.subheader("Well locations and elevation datum")
        new=st.data_editor(coords,hide_index=True,disabled=["Well"],key=f"coord_{st.session_state.revision}",width="stretch")
        if st.button("Save geometry",type="primary"):
            try:
                clean=validate_coords(new,wells)
                if survey is not None:trajectories(survey,wells,clean)
                st.session_state.coords=clean;st.session_state.revision+=1;st.rerun()
            except ValueError as e:st.error(str(e))
        st.download_button("Export coordinates",coords.to_csv(index=False),"well_coordinates.csv","text/csv")
    st.divider()
    st.subheader("Import interpretation data")
    left,right=st.columns(2)
    with left,st.container(border=True):
        st.markdown("**Coordinates CSV**")
        cf=st.file_uploader("Coordinates",type="csv",key="coordcsv")
        if st.button("Import coordinates",disabled=cf is None):
            try:
                clean=validate_coords(pd.read_csv(cf),wells)
                if survey is not None:trajectories(survey,wells,clean)
                st.session_state.coords=clean;st.session_state.revision+=1;st.rerun()
            except Exception as e:st.error(str(e))
        st.download_button("Coordinates CSV template",coords.to_csv(index=False),"coordinates_template.csv","text/csv")
    with right,st.container(border=True):
        st.markdown("**Formation picks CSV**")
        pf=st.file_uploader("Picks",type="csv",key="pickcsv")
        if st.button("Import picks",disabled=pf is None):
            try:
                d=pd.read_csv(pf);columns=["Formation"]+[w.name for w in wells]
                if set(d.columns)!=set(columns) or d.empty or d.Formation.isna().any() or d.Formation.astype(str).str.strip().eq("").any() or d.Formation.duplicated().any():raise ValueError("Use exact well names and unique formation labels.")
                d=d[columns];d[columns[1:]]=d[columns[1:]].apply(pd.to_numeric,errors="raise")
                issues=validate_picks(d,wells,allow_missing=True)
                if issues:raise ValueError("; ".join(issues))
                st.session_state.picks=d;clear_suggestions();st.session_state.revision+=1;st.rerun()
            except Exception as e:st.error(str(e))
        st.download_button("Picks CSV template",picks.to_csv(index=False),"picks_template.csv","text/csv")
    st.subheader("Directional surveys")
    st.caption("MD in metres, inclination from vertical, azimuth clockwise from grid north. Survey MD zero must match the log datum; coordinates are at MD zero. All wells require coverage. No extrapolation.")
    a,b=st.columns(2)
    with a,st.container(border=True):
        sf=st.file_uploader("Survey CSV",type="csv",key="surveycsv")
        if st.button("Load surveys",disabled=sf is None):
            try:
                d=pd.read_csv(sf);trajectories(d,wells,coords)
                st.session_state.survey=d;st.session_state.revision+=1;st.rerun()
            except Exception as e:st.error(str(e))
        st.download_button("Survey CSV template",survey_template(wells).to_csv(index=False),"survey_template.csv","text/csv")
        if st.session_state.demo and st.button("Try synthetic deviated wells"):
            st.session_state.survey=survey_template(wells,True);st.session_state.revision+=1;st.rerun()
        if survey is not None and st.button("Remove surveys / return to vertical mode"):
            st.session_state.survey=None;st.session_state.revision+=1;st.rerun()
    with b,st.container(border=True):
        if paths:
            summary=[]
            for w in wells:
                p=paths[w.name];xyz=p.at([w.depth[-1]])[0];delta=xyz-p.origin
                summary.append({"Well":w.name,"Base MD (m)":w.depth[-1],"TVD (m)":-delta[2],"Departure (m)":np.hypot(*delta[:2]),"Base elevation (m)":xyz[2]})
            st.dataframe(pd.DataFrame(summary).round(2),hide_index=True)
            st.download_button("Export loaded survey",survey.to_csv(index=False),"directional_survey.csv","text/csv")
        else:st.info("No surveys loaded. Geometry must be confirmed vertical before spatial analysis.")
    st.subheader("Export project")
    a,b=st.columns(2)
    buf=io.BytesIO()
    with zipfile.ZipFile(buf,"w",zipfile.ZIP_DEFLATED) as z:
        for f in (ROOT/"data").glob("*"):
            if f.is_file():z.write(f,f.name)
        dw,_,_=demo();z.writestr("demo_directional_survey.csv",survey_template(dw,True).to_csv(index=False))
    a.download_button("Download synthetic sample dataset (ZIP)",buf.getvalue(),"GeoCorrelate_sample.zip","application/zip")
    issues=validate_picks(picks,wells)
    report="<html><meta charset='utf-8'><title>GeoCorrelate technical report</title><style>body{font:15px Arial;max-width:1050px;margin:36px auto;color:#19394c}table{border-collapse:collapse;width:100%;margin:14px 0}td,th{padding:8px;border:1px solid #ccd9df;text-align:left}th{background:#e6f0f4}@media print{body{margin:10mm}table{font-size:10pt}}</style><h1>GeoCorrelate | Interpretation summary</h1>"
    report+="<p>"+("Synthetic dataset" if st.session_state.demo else "Imported dataset")+" · "+("Directional survey loaded" if paths else "Vertical assumption; verify before use")+"</p><h2>Log QC</h2>"+pd.DataFrame(rows).round(2).to_html(index=False)+"<h2>Formation picks (MD m)</h2>"+picks.to_html(index=False)+"<h2>Coordinate and datum inputs (m)</h2>"+coords.to_html(index=False)+"<h2>Pick QC</h2><p>"+html.escape("; ".join(issues) or "Complete and ordered; geological review required.")+"</p><p>Interpretation support only. No validation of reserves, faults, lithology or statistical confidence.</p></html>"
    b.download_button("Export printable technical report (HTML)",report,"GeoCorrelate_report.html","text/html")
else:
    st.subheader("Interpretation method and limits")
    st.markdown("""
    **Correlation workflow:** set reference picks, specify an expected shift if necessary, and search for related GR motifs in adjacent wells. Every candidate is scored by Pearson correlation over a local depth window with at least 80% overlapping valid samples. The score margin compares the best match against another distinct peak. The 0.55 / 0.80 thresholds and 0.08 margin are screening heuristics, not calibrated probabilities.

    **Interpretation:** edit the picks and save them after geological review. The application checks coverage and stratigraphic ordering. Repeated markers, faults, unconformities and missing sections require human judgment. No automatic claim of a geological correlation is made.

    **Geometry:** LAS depth units must be metres or feet, with feet converted to metres. The first view is measured depth. Common-elevation log panels assume vertical wells. Directional surveys use minimum curvature in 3D and structure mapping with matching MD zero, grid north and a common elevation datum. The textured fence requires vertically ordered intersections; use trajectory view for horizontal/upward intervals. The fence connects picks between adjacent wells only and does not estimate volumetric geology.

    **Data:** the initial four wells and marker depths are synthetic. Real LAS GR and optional resistivity curves can be uploaded. Curve aliases are a limited explicit list. Maps use bounded inverse-distance weighting (IDW), nearest observed-point distance and leave-one-out residuals; these are not calibrated uncertainty. No fault barriers, probabilistic uncertainty assessment or seismic integration is performed. Do not upload confidential data to public deployments.

    **Reading:** [AAPG cross sections](https://wiki.aapg.org/Geological_cross_sections) · [lasio documentation](https://lasio.readthedocs.io/).
    """)
st.divider()
st.caption("GeoCorrelate v0.4.1 · Interpretation support prototype · All candidates require geological review.")
