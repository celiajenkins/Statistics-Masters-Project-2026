# Boston: bike infrastructure and library use (Streamlit app)

An interactive companion to the thesis project. Tabs: **About the data**, **Find your tract** (address lookup), **Explore**, **Maps**, **Build a model**, **Main result**, **Limitations**.

## 1. What is in this folder
| File or folder | What it is | Edit it? |
|---|---|---|
| `app.py` | the app itself (you run this) | only to change layout or code |
| `app_text.py` | **all the fixed wording** (title, descriptions, captions, limitations) | **yes, to change any text** |
| `glm_core.py` | the model code the app calls (same methods as `modeling_glm.ipynb`) | no |
| `tract_finder.py` | address lookup and percentile helpers | no |
| `prepare_app_data.py` | run **once** to build the map files and copy the data into `data/` | only the file names at the top, if yours differ |
| `requirements.txt` | the packages the app needs | no |
| `data/` | everything the app reads at run time (created by `prepare_app_data.py`) | no |

The app only reads `data/`. Your original notebooks and files are never changed.

## 2. One-time set-up (about 10 to 15 minutes)
You need Python 3.10 to 3.12 and an internet connection for this part.

1. **Put the project in one folder**, for example `Documents/boston_app/`, containing everything in the table above.
2. **Open a terminal in that folder.** (Mac: right-click the folder, "New Terminal at Folder". Windows: open the folder, type `cmd` in the address bar. VS Code: Terminal, New Terminal.)
3. **Make a clean environment** (recommended so the app's packages do not interfere with your other work):
   - Mac/Linux: `python3 -m venv .venv` then `source .venv/bin/activate`
   - Windows: `python -m venv .venv` then `.venv\Scripts\activate`
4. **Install the app's packages:** `pip install -r requirements.txt`
5. **Install the two packages only the data step needs:** `pip install geopandas pygris`
   (geopandas can be difficult to install on Windows with pip; if it fails, use conda: `conda install -c conda-forge geopandas pygris`.)
6. **Gather the input files** next to `prepare_app_data.py`, or in one of the folders listed in `SEARCH_DIRS` at the top of that script. They are:
   - `A_cross_section_health_bike.csv` and `B_library_panel_quarterly.csv` (the merge notebook's outputs)
   - `infrastructure.geojson` (the City of Boston bike file)
   - `branches_geocoded.csv` and `library_quarterly_branch_clean.csv` (also written by the merge notebook; they put the library branches on the maps)
7. **Build the app's data:** `python prepare_app_data.py` (needs the internet once, to fetch tract outlines). It prints what it wrote. When it finishes, `data/` holds `tracts.geojson`, `bike_lanes.geojson`, `branches.csv` and the two CSVs.

If you skip step 7 the app still starts, but the maps, tract finder map and branch points will tell you to run it.

## 3. Running the app
In the same terminal, with the environment active:

    streamlit run app.py

A browser tab opens at **http://localhost:8501**. That address works only on your computer. To stop the app, click the terminal and press `Ctrl+C`. Closing the terminal also stops it. To start it again later: open a terminal in the folder, activate the environment (step 3 above), and run the same command.

**Where it "lives":** the app is just these files on your computer. Nothing is uploaded anywhere when you run it locally. The only outside connections are (a) the street-map background tiles and (b) the address lookup, which asks the US Census Bureau which tract an address is in.

## 4. Changing the wording
Open `app_text.py`, change the text between the quotation marks, save, and press **R** in the browser (or use the "Rerun" button). The title, description, data table, captions, caution statement and the whole limitations page are there. The plain-language interpretation under **Main result** and **Build a model** is generated from the live model numbers, so it is written in `app.py` (look for "Plain-language interpretation").

## 5. Presenting it (checklist)
**The day before**
- Run the app once on the computer you will present from, **from start to finish**, on the real room's network if you can.
- Click through every tab. The first time you open **Main result** and **Build a model** the app fits models (a few seconds); afterwards the results are cached, so do this before the audience arrives.
- In **Build a model**, click "Check how well this model predicts held-out tracts" once, so that result is warm too.
- Choose two or three addresses to demo and test them in **Find your tract** (one with high bike infrastructure, one with low). Write them down.
- Take **screenshots or a short screen recording** of each tab as a backup.

**Before you start**
- Close other programs; set the browser zoom to 110% to 125% so the back of the room can read it; use full screen (F11).
- Start the app **before** the talk, and leave the terminal running behind the browser.
- Have a phone hotspot ready.

**If the internet is bad**
- The street-map background will not load: tick **"Plain map background"** in the left sidebar. The tracts, bike lanes and branch points still show.
- The address lookup will say the Census service could not be reached: use **"Or pick a tract number instead"** on the same tab.

**Suggested 5-minute walk-through**
1. **About the data** (30 s): the question, the three data sources, 195 tracts.
2. **Maps** (60 s): color tracts by bike density, then by library use; turn on bike lanes and branch points (bigger = more use).
3. **Find your tract** (60 s): type an address; show the percentile chart and the health scatterplot with the tract marked.
4. **Build a model** (60 s): add or remove a control and show how the bike effect moves.
5. **Main result + Limitations** (60 s): read the interpretation, then the caution.

## 6. Putting it online (optional)
- **Streamlit Community Cloud** (free): put the folder, including `data/`, in a GitHub repository and deploy it at share.streamlit.io, choosing `app.py` as the main file. The geopandas and pygris packages are **not** needed there (the maps are already built into `data/`). A public repository makes the data files public, so check that this is fine for your course and the data sources. The first load after the app has been idle can take about a minute, so open it before you present.
- The online version still needs the audience's (or your) internet for the map tiles and the address lookup.

## 7. If something goes wrong
| Symptom | Fix |
|---|---|
| `streamlit: command not found` | the environment is not active: repeat the activate command in step 2 |
| "Data files not found" | run `python prepare_app_data.py`, or check that the two CSVs are in `data/` |
| Maps tab asks you to run the data step | run `python prepare_app_data.py` (needs geopandas, pygris) |
| No branch points on the map | `data/branches.csv` is missing: put `branches_geocoded.csv` and `library_quarterly_branch_clean.csv` where the script can find them and run it again |
| Map background is blank | no internet: use "Plain map background" in the sidebar |
| Address lookup fails | no internet or the Census service is down; use the tract dropdown |
| Port already in use | an old copy is still running: close it, or run `streamlit run app.py --server.port 8502` |
| Plots look wrong after editing data | in the browser press **C** then "Clear cache", then **R** |

## Notes on the methods
- Effects in the model pages are per +1 standard deviation of each variable. Poisson effects are rate ratios; Gaussian effects are changes in the library-use index (PC1) in SD units. Standard errors are robust (clustered by tract in the panel).
- Cross-validation in the app standardizes inside each fold; the panel uses hold-out-by-tract folds.
- The address lookup uses the US Census Bureau's geocoder; the app does not store addresses.
