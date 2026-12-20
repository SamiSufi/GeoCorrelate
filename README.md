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

1. **Correlation** opens with four reproducible synthetic vertical wells. GR and deep resistivity tracks are shown side by side. Color-filled ribbons connect interpreted formation boundaries across the gaps between logs.
2. Edit reference markers in the Formation picks table, then save them. Set reference well, local waveform window and search radius. Optionally provide expected depth shifts. Run Find matching markers.
3. Open Suggested picks. Review similarity scores and competing peaks. Strong waveform matches are preselected. Select or deselect individual suggestions and apply only the chosen picks. Manually edit any working pick and save. Export working picks and candidate review CSVs.
4. Choose measured depth, flatten on a named marker, or common elevation (vertical wells with verified datum only).
5. Open 3D fence, verify the geometry and use Reveal formations to animate the interpreted curtain. Drag to rotate. The fence connects consecutive wells only; it does not interpolate a reservoir volume.
6. Data & QC accepts 2–8 LAS files. Log quality lists coverage and depth limits. Supply local easting, northing and elevation of the log's depth datum in metres. Imported geometry defaults are illustrative; verify them before use. Export picks before replacing a dataset.

## Inputs and assumptions

- LAS 1.2/2.0 via lasio, depth units m or ft (converted). Recognized gamma ray aliases: GR, GRC, CGR, SGR, GAMMA, GAM, GR_ED. Deep resistivity optional: RT, LLD, ILD, RESD, RDEP, AT90, RD, RES, RLA5.
- Measured depths are retained. Gamma-ray matching uses normalized Pearson correlation in a local depth window. No extrapolation or bridging substantial missing intervals. Reject windows with under 80% coverage. Separate nearby peaks using a minimum independent offset and a score margin.
- Scores are waveform similarity, not calibrated geological probabilities. Weak, ambiguous or edge solutions need interpreter review. Formation names are supplied by the interpreter. Automated suggestions do not infer lithology/ages or account for fault throws, missing sections, unconformities or deviated wells.
- GR is displayed on 0–150 API and resistivity on 0.1–1000 ohm m log scale. Values outside these ranges are visually clipped; hover shows original retained values. Input curves are assumed to use those units.
- No real field data included. Four demo LAS files and known formation markers are in data/. All are synthetic.
- Common elevation and fence require vertical wells and consistent datum elevations. Do not mistake measured depth for TVD in deviated wells. Vertical exaggeration is used in the 3D diagram.
- The browser app is a prototype and needs independent geological validation before field use. Do not upload confidential logs to public hosting. Session picks are not persistent; export before closing.

## Tests

```sh
python -m unittest discover -s tests -v
```

Ten automated engine/UI tests cover known waveform shifts, missing and flat windows, gaps, ordering, synthetic known picks, LAS feet conversions, figure construction and Streamlit workflow. GitHub Actions runs on push and pull request.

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
