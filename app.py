from pathlib import Path
import hashlib
import numpy as np
import pandas as pd
import streamlit as st
import streamlit.components.v1 as components
from geocorrelate.scene import render_scene
from geocorrelate.engine import read_las, calculate_suggestions, validate_picks
from geocorrelate.demo import demo
from geocorrelate.charts import section, fence, evidence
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
def load_demo():
    st.session_state.wells,st.session_state.picks,st.session_state.coords=demo()
    st.session_state.demo=True;clear_suggestions();st.session_state.revision+=1
def clear_suggestions():
    st.session_state.suggestions=None;st.session_state.proposed=None;st.session_state.suggestion_ref=None
def import_wells(files):
    if not 2<=len(files)<=8:raise ValueError("Upload 2–8 LAS files.")
    ws=[read_las(f.getvalue(),f.name) for f in files]
    if len(set(w.name for w in ws))!=len(ws):raise ValueError("Use unique filenames.")
    first=ws[0];p=pd.DataFrame({"Formation":["Marker 1","Marker 2","Marker 3"]})
    for i,w in enumerate(ws):p[w.name]=np.linspace(w.depth[0]+.25*np.ptp(w.depth),w.depth[0]+.75*np.ptp(w.depth),3) if i==0 else np.nan
    st.session_state.wells=ws;st.session_state.picks=p
    st.session_state.coords=pd.DataFrame({"Well":[w.name for w in ws],"Easting_m":np.arange(len(ws))*1000.,"Northing_m":0.,"Datum_elev_m":0.})
    st.session_state.demo=False;clear_suggestions();st.session_state.revision+=1
wells=st.session_state.wells;picks=st.session_state.picks;coords=st.session_state.coords
page=st.radio("Workspace",["Correlation","3D fence","Data & QC","Method"],horizontal=True,label_visibility="collapsed")
st.caption("Synthetic demonstration · 4 vertical wells · depths in metres" if st.session_state.demo else f"Imported dataset · {len(wells)} wells · depth converted to metres")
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
            use_elev=st.checkbox("All wells vertical; elevations verified",value=st.session_state.demo)
            if not use_elev:st.caption("Showing MD until confirmed.")
        with st.expander("Track appearance"):
            gr_max=st.selectbox("GR full-scale (API)",[100,150,200,250],index=1)
            gr_fill=st.checkbox("Shade GR track",value=True)
            pick_labels=st.checkbox("Display pick MD values",value=False)
        st.caption("GR waveform similarity guides interpretation. Review changes at each well.")
    if go:
        with st.spinner("Matching reference windows across wells…"):
            try:
                proposed,results=calculate_suggestions(wells,picks,search,window,offsets,reference=[w.name for w in wells].index(ref))
                st.session_state.proposed=proposed;st.session_state.suggestions=results;st.session_state.suggestion_ref=ref;st.session_state.match_settings=(search,window,offsets);st.session_state.revision+=1
            except (ValueError, IndexError) as e:st.error(str(e))
    with view:
        tab1,tab2=st.tabs(["Correlation panel","Suggested picks"])
        with tab1:
            st.markdown("##### Well-log section")
            plot(section(wells,picks,flatten,coords,use_elev,gr_max,gr_fill,pick_labels),"section")
            st.caption("Equal well spacing · GR linear scale and RT log scale · shading denotes GR amplitude, not lithology · hover logs and ties for original values.")
        with tab2:
            if st.session_state.proposed is None:st.info("Run Find matching markers to review candidates.")
            else:
                r=st.session_state.suggestions
                st.caption(f"Reference: {st.session_state.suggestion_ref} · similarity is normalized GR correlation, not geological confidence.")
                review=r.round(3).copy()
                review.insert(0,"Use",r.status.eq("Strong waveform match"))
                review=st.data_editor(review,hide_index=True,width="stretch",key=f"review_{st.session_state.revision}",disabled=list(r.columns),column_config={"Use":st.column_config.CheckboxColumn("Use")})
                candidate=picks.copy()
                for idx,row in review.iterrows():
                    if row.Use and np.isfinite(r.loc[idx,"depth_m"]):
                        candidate.loc[candidate.Formation==row.marker,row.well]=r.loc[idx,"depth_m"]
                issues=validate_picks(candidate,wells,allow_missing=True)
                for issue in issues:st.warning(issue)
                plot(section(wells,candidate,flatten,coords,use_elev,gr_max,gr_fill,pick_labels),"candidates")
                st.caption("Strong matches are preselected. Other candidates require a deliberate selection; unselected working picks are unchanged.")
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
        confirmed=st.checkbox("All wells vertical and coordinates/datum verified",value=st.session_state.demo)
        st.caption("For deviated wells, convert MD picks to TVD externally. Default imported coordinates are illustrative.")
        if st.session_state.demo:st.caption("Demo local coordinates are synthetic.")
        viz=st.radio("Display",["Textured 3D","Technical plot"])
        st.write("Use **Play reveal** to build the fence one interval at a time. Click a formation in the legend to isolate it.")
        st.caption("Adjust vertical exaggeration and turn on GR traces in the viewer. The fence connects interpreted picks; no reservoir volume is inferred.")
    with c2:
        if confirmed:
            try:
                if viz=="Textured 3D":
                    components.html(render_scene(wells,picks,coords,st.session_state.demo),height=810,scrolling=True)
                else:plot(fence(wells,picks,coords),"fence")
            except ValueError as e:st.warning(str(e))
        else:st.info("Verify vertical wells and section geometry in Data & QC before showing the depth fence.")
    st.dataframe(coords,hide_index=True,width="stretch")
elif page=="Data & QC":
    a,b=st.columns([1.2,2.5])
    with a,st.container(border=True):
        st.subheader("Load LAS wells")
        files=st.file_uploader("2–8 LAS files",type=["las"],accept_multiple_files=True)
        if st.button("Open dataset",disabled=not files,type="primary"):
            try:import_wells(files);st.rerun()
            except Exception as e:st.error(f"Import failed: {e}")
        st.button("Restore demo wells",on_click=load_demo)
        st.caption("Import replaces current working picks. Export them first. Files are processed in the application session.")
    with b:
        st.subheader("Log quality")
        rows=[]
        for w in wells:
            rows.append({"Well":w.name,"Source":w.source,"Samples":len(w.depth),"Top MD (m)":w.depth[0],"Base MD (m)":w.depth[-1],"GR coverage %":100*np.isfinite(w.gr).mean(),"RT coverage %":100*np.isfinite(w.rt).mean()})
        st.dataframe(pd.DataFrame(rows).round(2),hide_index=True,width="stretch")
        st.subheader("Well locations and elevation datum")
        new=st.data_editor(coords,hide_index=True,disabled=["Well"],key=f"coord_{st.session_state.revision}",width="stretch")
        if st.button("Save geometry",type="primary"):
            if not np.isfinite(new[["Easting_m","Northing_m","Datum_elev_m"]].to_numpy(float)).all():st.error("All coordinate values must be finite.")
            else:st.session_state.coords=new;st.session_state.revision+=1;st.rerun()
        st.download_button("Export coordinates",coords.to_csv(index=False),"well_coordinates.csv","text/csv")
else:
    st.subheader("Interpretation method and limits")
    st.markdown("""
    **Correlation workflow:** set reference picks, specify an expected shift if necessary, and search for related GR motifs in adjacent wells. Every candidate is scored by Pearson correlation over a local depth window with at least 80% overlapping valid samples. The score margin compares the best match against another distinct peak. The 0.55 / 0.80 thresholds and 0.08 margin are screening heuristics, not calibrated probabilities.

    **Interpretation:** edit the picks and save them after geological review. The application checks coverage and stratigraphic ordering. Repeated markers, faults, unconformities and missing sections require human judgment. No automatic claim of a geological correlation is made.

    **Geometry:** LAS depth units must be metres or feet, with feet converted to metres. The first view is measured depth. Common-elevation and 3D fence modes assume vertical wells and verified elevation datum. The fence connects picks between adjacent wells only and does not estimate volumetric geology.

    **Data:** the initial four wells and marker depths are synthetic. Real LAS GR and optional resistivity curves can be uploaded. Curve aliases are a limited explicit list. No probabilistic uncertainty assessment or seismic integration is performed. Do not upload confidential data to public deployments.

    **Reading:** [AAPG cross sections](https://wiki.aapg.org/Geological_cross_sections) · [lasio documentation](https://lasio.readthedocs.io/).
    """)
st.divider()
st.caption("GeoCorrelate v0.3 · Interpretation support prototype · All candidates require geological review.")
