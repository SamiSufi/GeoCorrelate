# GeoCorrelate
A light-themed multi-well stratigraphic interpretation workbench for petroleum geologists and subsurface teams.

## Quick start

Python 3.12.

```sh
pip install -r requirements.txt
streamlit run app.py
```

For Streamlit Community Cloud, create a GitHub repository, commit the contents of this folder preserving subfolders and dotfiles, then select main and app.py. No secrets are required.

## Workflow

1. **Correlation** opens with four reproducible synthetic vertical wells. GR and deep resistivity tracks are shown side by side, with independent scale ticks and fine grid lines. GR shading, display scale and MD pick labels are adjustable. Color-filled ribbons connect interpreted formation boundaries across the gaps between logs.
2. Edit reference markers in the Formation picks table, then save them. Set reference well, local waveform window and search radius. Optionally provide expected depth shifts. Run Find matching markers.
3. Open Suggested picks. Review similarity scores and competing peaks. No candidates are preselected. Explicitly select or deselect individual suggestions and apply only the chosen picks. Manually edit any working pick and save. Export working picks and candidate review CSVs.
4. Choose measured depth, flatten on a named marker, or common elevation (vertical wells with verified datum only).
5. Open 3D fence, verify the geometry and use Play reveal in the textured 3D viewer. Drag to orbit, scrub the reveal, isolate intervals, change vertical exaggeration or camera movement, switch the calibrated common-datum vertical axis between depth below zero and elevation, inspect measured depth/elevation on formation-marker hover, enable GR tracks and export a PNG or record a video (MP4 where supported, otherwise WebM). The technical Plotly view remains available, and survey-backed datasets have a full 3D trajectory view. The fence connects consecutive wells only; it does not interpolate a reservoir volume.
6. Data & QC accepts 2–8 LAS files. Log quality lists coverage and depth limits. Supply local easting, northing and elevation of the log's depth datum in metres. Imported geometry defaults are illustrative; verify them before use. Export picks before replacing a dataset.

## v0.4 spatial workspace

- Data & QC imports coordinates and formation picks from CSV, and directional surveys with columns Well, MD_m, Inclination_deg, Azimuth_deg. Every survey starts at MD zero (same reference as LAS and coordinate datum), with unique increasing stations through the log base. Inclination is measured from vertical; azimuth is clockwise from grid north. Coordinates and elevations must share one projected or local coordinate reference. Survey interpolation uses minimum curvature, including fractional-station arc integration; no extrapolation. Try the synthetic deviated-well demo and full trajectory view, which includes the path from MD zero. The textured fence displays the logged interval and is intended only for descending, ordered marker intersections.
- Maps: structure elevations use actual marker intersection coordinates. Vertical interval thickness (isochore, not true stratigraphic thickness) is available only in confirmed vertical-well mode. IDW estimates are restricted to the convex hull of at least three non-collinear control points. Distance to nearest control and leave-one-out residuals indicate data support, not probability/confidence. No extrapolated grid outside the hull; leave-one-out diagnostics may extrapolate. Export points and grids as CSV.
- Correlation panel allows a selected well sequence. This is an ordered well-to-well section, not an arbitrary spatial transect or azimuthal projection. Imported wells start with blank working picks.
- Enhanced QC flags missing/unknown curve units, gaps, coverage, duplicate depths and masked invalid values. QC is screening only, not a substitute for manual log QC or unit verification. Export printable HTML interpretation summary and download the synthetic sample ZIP.
- No fault modelling, seismic integration, true stratigraphic thickness calculation or field validation.

Method references: [Minimum curvature survey equations](https://www.geokniga.org/sites/geokniga/files/books/directional-drilling-advanced-trajectory-modelling.pdf); [JRC interpolation methods](https://remon.jrc.ec.europa.eu/media/3ec98c2c-1c09-400f-b539-b452d2c761d1/6W4Atw/Atlas/PDF%20Files/JRC_EANR_Chapter_02.pdf).

## Inputs and assumptions

- LAS 1.2/2.0 via lasio, depth units m or ft (converted). Recognized gamma ray aliases: GR, GRC, CGR, SGR, GAMMA, GAM, GR_ED. Deep resistivity optional: RT, LLD, ILD, RESD, RDEP, AT90, RD, RES, RLA5.
- Measured depths are retained. Gamma-ray matching uses normalized Pearson correlation in a local depth window. No extrapolation or bridging substantial missing intervals. Reject windows with under 80% coverage. Separate nearby peaks using a minimum independent offset and a score margin.
- Scores are waveform similarity, not calibrated geological probabilities. Weak, ambiguous or edge solutions need interpreter review. Formation names are supplied by the interpreter. Automated suggestions do not infer lithology/ages or account for fault throws, missing sections, unconformities or deviated wells.
- GR is displayed on 0–150 API and resistivity on 0.1–1000 ohm m log scale. Values outside these ranges are visually clipped; hover shows original retained values. Input curves are assumed to use those units.
- No real field data included. Four demo LAS files and known formation markers are in data/. All are synthetic.
- Common-elevation log panels require vertical wells; survey-backed fences require descending, vertically ordered intersections and a consistent datum. Do not mistake measured depth for TVD in deviated wells. Vertical exaggeration is used in the 3D diagram.
- The browser app is a prototype and needs independent geological validation before field use. Do not upload confidential logs to public hosting. Session picks are not persistent; export before closing.

## 3D scene rendering

The textured renderer uses Three.js (MIT license; bundled license at geocorrelate/visual/LICENSE-three.txt) with OrbitControls. It is bundled locally, so viewing does not need an external asset CDN. Rock textures are procedural illustrations, not inferred lithology or core photographs. The fixed narrow section curtain is for presentation only. Elevation is computed from the verified datum and MD for vertical wells, or from minimum-curvature trajectories when surveys are loaded, then vertically exaggerated as selected. The progressive reveal is an interpretation playback, not a depositional simulation. Modern WebGL and gzip support are required; the technical plot is the fallback.

To rebuild the vendored JavaScript from source:

```sh
cd assets_build
npm ci
node build.mjs
```

## Tests

```sh
python -m unittest discover -s tests -v
```

Automated engine/UI tests cover known waveform shifts, missing and flat windows, gaps, ordering, synthetic known picks, LAS feet conversions, figure construction Streamlit workflow, and exact scene geometry/payload safeguards. GitHub Actions runs on push and pull request.

## Background reading

- AAPG Wiki: https://wiki.aapg.org/Geological_cross_sections
- lasio: https://lasio.readthedocs.io/

## Project structure

- app.py: Streamlit workspace
- geocorrelate/engine.py: LAS ingestion, matching, pick checks
- geocorrelate/charts.py: multiwell tracks and animated 3D fence
- geocorrelate/demo.py: seeded synthetic wells
- data/: sample LAS and picks
- tests/: verification suite

Source supplied for portfolio use; choose a license before offering the code for reuse.
