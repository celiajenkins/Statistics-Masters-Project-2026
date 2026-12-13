"""Bike infrastructure and library use in Boston census tracts - interactive project app.
Run:  streamlit run app.py        (see README.md for the one-time data preparation)"""
import inspect, json
from pathlib import Path
import numpy as np, pandas as pd, streamlit as st
import plotly.express as px, plotly.graph_objects as go
from plotly.subplots import make_subplots
import glm_core as core
import tract_finder as tf
import app_text as T

st.set_page_config(page_title="Bike infrastructure and library use in Boston", layout="wide")
DATA = Path(__file__).parent / "data"
BLUE, ORANGE, GREY = "#2f6f9f", "#c4571a", "#888888"
SEQ3 = ["#a9c6dd", "#5b93bd", "#1f4f78"]
BIKE_STYLE = {"shared_lane": ("#1b9e77", 1.0, "shared lane (sharrow)"), "bike_lane": ("#0072b2", 1.5, "painted bike lane"),
              "path": ("#d55e00", 1.8, "shared-use path"), "separated": ("#e6007e", 2.2, "separated / protected lane")}
NEW_MAPS = hasattr(px, "choropleth_map")                                  # plotly >= 5.24 uses MapLibre (no token); older versions use Mapbox styles
HAS_WIDTH = "width" in inspect.signature(st.plotly_chart).parameters      # newer Streamlit renamed use_container_width

def show(fig):
    st.plotly_chart(fig, width="stretch") if HAS_WIDTH else st.plotly_chart(fig, use_container_width=True)

def style(fig, h=450):
    fig.update_layout(template="simple_white", height=h, margin=dict(l=10, r=10, t=50, b=10), font=dict(color="#222222"))
    return fig

# ------------------------------------------------------------------ data
@st.cache_data(show_spinner="Loading data...")
def load_data():
    cs = core.load_cross_section(DATA / "A_cross_section_health_bike.csv"); panel = core.load_panel(DATA / "B_library_panel_quarterly.csv")
    return cs, panel

@st.cache_data(show_spinner=False)
def get_panel(include_recovery):
    _, panel = load_data(); return core.panel_sample(panel, include_recovery)

@st.cache_data(show_spinner="Loading map files...")
def load_geo():
    tracts, bikes = None, []
    if (DATA / "tracts.geojson").exists(): tracts = json.loads((DATA / "tracts.geojson").read_text())
    if (DATA / "bike_lanes.geojson").exists():
        for f in json.loads((DATA / "bike_lanes.geojson").read_text())["features"]:
            g = f["geometry"]; lines = [g["coordinates"]] if g["type"] == "LineString" else g["coordinates"] if g["type"] == "MultiLineString" else []
            y = f["properties"].get("year"); bikes.append((f["properties"]["group"], np.nan if y is None else float(y), lines))
    return tracts, bikes

@st.cache_data(show_spinner=False)
def load_branches():
    p = DATA / "branches.csv"
    return pd.read_csv(p) if p.exists() else None

BRANCH_METRICS = {"programs": "programs per quarter", "visitors": "visitors per quarter", "items_checked_out": "items checked out per quarter", "reach": "total reach per quarter"}
PURPLE = "#8a5fb3"

def branch_traces(branches, metric):
    """Two marker layers (a white halo, then purple circles) sized by a library-use measure; Plotly map markers have no outline option."""
    Scatter = go.Scattermap if hasattr(go, "Scattermap") else go.Scattermapbox
    b = branches.dropna(subset=["lat", "lon"]).copy(); size = tf.branch_sizes(b[metric])
    text = [f"<b>{r['name']}</b><br>{r['address']}<br>" + "<br>".join(f"{lab}: {r[k]:,.0f}" for k, lab in BRANCH_METRICS.items() if pd.notna(r[k])) for _, r in b.iterrows()]
    halo = Scatter(lon=b["lon"], lat=b["lat"], mode="markers", marker=dict(size=size + 4, color="white", opacity=0.95), hoverinfo="skip", showlegend=False)
    pts = Scatter(lon=b["lon"], lat=b["lat"], mode="markers", marker=dict(size=size, color=PURPLE, opacity=0.9), text=text, hovertemplate="%{text}<extra></extra>",
                  name=f"Library branch (size = {BRANCH_METRICS[metric]})")
    return [halo, pts]

if not (DATA / "A_cross_section_health_bike.csv").exists() or not (DATA / "B_library_panel_quarterly.csv").exists():
    st.error("Data files not found. Put A_cross_section_health_bike.csv and B_library_panel_quarterly.csv in the app's data/ folder (python prepare_app_data.py does this for you). See README.md.")
    st.stop()
cs, panel_all = load_data(); tract_geo, bike_segs = load_geo(); branch_df = load_branches()
with st.sidebar:
    st.markdown("**Presenting?**")
    plain_bg = st.checkbox("Plain map background (use this if there is no internet)", value=False, help="The street-map background is downloaded from the internet. A plain background works offline; the tracts, bike lanes and branches still show.")
MAP_STYLE = "white-bg" if plain_bg else "carto-positron"

GROUPS = {"Library use": ["lib_pc1"] + core.LIB_CS + ["dist_nearest_branch_km"],
          "Bike infrastructure": [c for c in cs.columns if c.startswith("bike_density_")],
          "Demographics and housing": ["NoCar", "Poverty150", "CostBurdenedHousing", "Over65", "Under17", "Minority", "log_pop_density"] + core.RACE,
          "Health (CDC PLACES)": core.HEALTH}
GROUPS = {k: [c for c in v if c in cs.columns] for k, v in GROUPS.items()}
ALL_VARS = [c for v in GROUPS.values() for c in v]
def var_select(text, default, key, container=st):
    return container.selectbox(text, ALL_VARS, index=ALL_VARS.index(default) if default in ALL_VARS else 0, format_func=core.label, key=key)

# ------------------------------------------------------------------ header
st.title(T.TITLE)
st.markdown(T.INTRO)
tab_about, tab_find, tab_explore, tab_maps, tab_models, tab_result, tab_limits = st.tabs(["About the data", "Find your tract", "Explore", "Maps", "Build a model", "Main result", "Limitations"])

# ------------------------------------------------------------------ About
with tab_about:
    c1, c2, c3, c4 = st.columns(4)
    c1.metric("Census tracts", f"{len(cs)}"); c2.metric("Tract-quarters (pre-pandemic panel)", f"{(panel_all['period'] == 'pre_pandemic').sum():,}")
    c3.metric("Variables per tract", f"{len([c for c in cs.columns if c not in ('lib_pc1', '_share', 'log_pop_density', 'log_dist_branch')])}"); c4.metric("Share of library-use variance in PC1", f"{cs['_share'].iloc[0]:.0%}" if "_share" in cs else "n/a")
    st.subheader("The question")
    st.markdown(T.ABOUT_QUESTION)
    st.subheader("The data")
    st.dataframe(pd.DataFrame(T.SOURCES), hide_index=True)
    st.subheader("Two datasets")
    st.markdown(T.ABOUT_DATASETS)
    st.subheader("Look at the variables")
    grp = st.selectbox("Variable group", list(GROUPS), key="about_grp")
    desc = cs[GROUPS[grp]].describe().T[["count", "mean", "std", "min", "50%", "max"]].round(2); desc.insert(0, "variable", [core.label(c) for c in desc.index])
    st.dataframe(desc.rename(columns={"50%": "median"}), hide_index=True)
    with st.expander("Missing values by column"):
        miss = cs.isna().sum(); miss = miss[miss > 0]; st.write("No missing values." if miss.empty else miss.rename("missing").to_frame())

# ------------------------------------------------------------------ Explore
with tab_explore:
    st.subheader("Explore relationships")
    view = st.radio("Choose a view", ["Scatterplot", "Compare groups of tracts", "Correlation heat map", "Change over time"], horizontal=True)
    if view == "Scatterplot":
        a, b, c = st.columns(3)
        xv = var_select("x axis", "bike_density_total_end2022", "sx", a); yv = var_select("y axis", "lib_pc1", "sy", b)
        colv = c.selectbox("Colour by", ["(none)"] + ALL_VARS, format_func=lambda v: v if v == "(none)" else core.label(v), key="sc")
        l1, l2, l3 = st.columns(3); logx = l1.checkbox("log x axis (values above 0 only)"); logy = l2.checkbox("log y axis (values above 0 only)"); trend = l3.checkbox("show straight-line trend", value=True)
        d = cs[["GEOID", xv, yv] + ([colv] if colv != "(none)" else [])].dropna()
        if logx: d = d[d[xv] > 0]
        if logy: d = d[d[yv] > 0]
        fig = px.scatter(d, x=xv, y=yv, color=None if colv == "(none)" else colv, hover_name="GEOID", opacity=0.75, color_continuous_scale="Blues",
                         labels={xv: core.label(xv), yv: core.label(yv), **({colv: core.label(colv)} if colv != "(none)" else {})}, log_x=logx, log_y=logy)
        if colv == "(none)": fig.update_traces(marker=dict(color=BLUE, size=8))
        if trend and len(d) > 3:
            xs = np.log(d[xv]) if logx else d[xv]; ys = np.log(d[yv]) if logy else d[yv]; k = np.polyfit(xs, ys, 1); gx = np.linspace(xs.min(), xs.max(), 50)
            fig.add_trace(go.Scatter(x=np.exp(gx) if logx else gx, y=np.exp(np.polyval(k, gx)) if logy else np.polyval(k, gx), mode="lines", line=dict(color=ORANGE, width=3), name="straight-line trend"))
        show(style(fig, 520)); rho = d[[xv, yv]].corr(method="spearman").iloc[0, 1]
        st.caption(T.EXPLORE_SCATTER_NOTE.format(rho=rho, n=len(d)))
    elif view == "Compare groups of tracts":
        a, b, c, d_ = st.columns(4)
        xv = var_select("Group tracts by", "bike_density_total_end2022", "gx", a); yv = var_select("and compare", "lib_pc1", "gy", b)
        nb = c.slider("Number of groups", 3, 10, 5); stat = d_.selectbox("Statistic", ["mean (95% CI)", "median (bootstrap 95% CI)"])
        d = cs[[xv, yv]].dropna().copy(); d["bin"] = pd.qcut(d[xv].rank(method="first"), nb, labels=False) + 1; rng = np.random.RandomState(0); rows = []
        for k_, g in d.groupby("bin"):
            v = g[yv].values
            if stat.startswith("mean"):
                m = v.mean(); h = 1.96 * v.std(ddof=1) / np.sqrt(len(v)) if len(v) > 1 else 0; lo, hi = m - h, m + h
            else:
                m = np.median(v); bs = np.median(rng.choice(v, (1000, len(v))), axis=1); lo, hi = np.percentile(bs, [2.5, 97.5])
            rows.append(dict(group=k_, centre=m, lo=lo, hi=hi, n=len(v), x_lo=g[xv].min(), x_hi=g[xv].max()))
        r = pd.DataFrame(rows)
        fig = go.Figure(go.Scatter(x=r["group"], y=r["centre"], mode="markers+lines", line=dict(color=BLUE, width=2), marker=dict(size=9, color=BLUE),
                                   error_y=dict(type="data", symmetric=False, array=r["hi"] - r["centre"], arrayminus=r["centre"] - r["lo"], color=BLUE),
                                   customdata=np.stack([r["n"], r["x_lo"], r["x_hi"]], axis=1), hovertemplate="group %{x}<br>%{y:.2f}<br>n=%{customdata[0]}<br>range %{customdata[1]:.2f} to %{customdata[2]:.2f}<extra></extra>"))
        fig.update_layout(xaxis_title=f"Groups of tracts, lowest to highest {core.label(xv)}", yaxis_title=f"{'Mean' if stat.startswith('mean') else 'Median'} of {core.label(yv)}", xaxis=dict(dtick=1))
        show(style(fig, 450)); st.caption(T.EXPLORE_BINNED_NOTE)
    elif view == "Correlation heat map":
        pick = st.multiselect("Variables to include", ALL_VARS, default=["lib_pc1", "lib_programs_wsum_pre", "bike_density_total_end2022", "NoCar", "Poverty150", "Minority", "log_pop_density", "dist_nearest_branch_km"],
                              format_func=core.label)
        if len(pick) >= 2:
            cm = cs[pick].corr(method="spearman").rename(index=core.label, columns=core.label)
            fig = px.imshow(cm, text_auto=".2f", color_continuous_scale="RdBu_r", zmin=-1, zmax=1, aspect="auto"); show(style(fig, 560))
            st.caption(T.EXPLORE_HEATMAP_NOTE)
        else: st.info("Pick at least two variables.")
    else:
        inc = st.checkbox("Include the two recovery quarters (FY22 Q3-Q4)", value=False); pn, qs = get_panel(inc)
        a, b = st.columns(2); outc = b.selectbox("Outcome", ["lib_pc1"] + core.LIB_PANEL, format_func=core.label)
        gvars = [c for c in ["bike_density_total_stock", "NoCar", "Poverty150", "Minority", "log_pop_density"] if c in pn.columns]
        gv = a.selectbox("Split tracts into thirds by", gvars, format_func=core.label)
        tm = pn.groupby("GEOID")[gv].mean(); grp_ = pd.qcut(tm, 3, labels=["lowest third", "middle third", "highest third"]); pn2 = pn.assign(g=pn["GEOID"].map(grp_))
        fig = go.Figure()
        for gname, col in zip(["lowest third", "middle third", "highest third"], SEQ3):
            s = pn2[pn2.g == gname].groupby("t")[outc].mean(); fig.add_trace(go.Scatter(x=[qs[i] for i in s.index], y=s.values, mode="lines+markers", name=gname, line=dict(color=col, width=3)))
        fig.update_layout(xaxis_title="Fiscal quarter", yaxis_title=f"Mean {core.label(outc)}", legend_title=core.label(gv)); show(style(fig, 450))
        st.caption(T.EXPLORE_TIME_NOTE)

# ------------------------------------------------------------------ Maps
with tab_maps:
    st.subheader("Maps of Boston census tracts")
    if tract_geo is None:
        st.warning("Map files not found. Run `python prepare_app_data.py` once (needs geopandas and pygris) to create data/tracts.geojson and data/bike_lanes.geojson, then restart the app.")
    else:
        a, b, c = st.columns([2, 2, 2])
        two = a.checkbox("Show two maps side by side", value=False); robust = b.checkbox("Clip colours to the 2nd-98th percentile", value=True)
        scale = c.selectbox("Colour scale", ["Blues", "Purples", "Oranges", "Greens", "Viridis"])
        o1, o2, o3 = st.columns([1, 2, 2])
        overlay = o1.checkbox("Show bike lanes", value=True)
        kinds = o2.multiselect("Lane types", list(BIKE_STYLE), default=list(BIKE_STYLE), format_func=lambda k: BIKE_STYLE[k][2])
        yrs = [int(y) for _, y, _ in bike_segs if np.isfinite(y) and y >= 2000]; ymax = o3.slider("Lanes installed by year (undated lanes assumed old)", min(yrs) if yrs else 2010, max(yrs) if yrs else 2022, max(yrs) if yrs else 2022)
        b1, b2 = st.columns([1, 2])
        show_br = b1.checkbox("Show library branches", value=branch_df is not None, disabled=branch_df is None)
        br_metric = b2.selectbox("Size branches by", list(BRANCH_METRICS), format_func=lambda k: BRANCH_METRICS[k].capitalize(), disabled=branch_df is None, key="br_metric")
        if branch_df is None: st.caption("Library branch points need data/branches.csv: run `python prepare_app_data.py` again (see README).")
        mp_vars = st.columns(2 if two else 1)

        def draw(var, container):
            d = cs[["GEOID", var]].dropna(); lo, hi = (d[var].quantile(.02), d[var].quantile(.98)) if robust else (d[var].min(), d[var].max())
            kw = dict(geojson=tract_geo, locations="GEOID", featureidkey="properties.GEOID", color=var, color_continuous_scale=scale, range_color=(lo, hi), opacity=0.8, zoom=10.8,
                      center={"lat": 42.32, "lon": -71.08}, hover_name="GEOID", labels={var: core.label(var)})
            fig = px.choropleth_map(d, map_style=MAP_STYLE, **kw) if NEW_MAPS else px.choropleth_mapbox(d, mapbox_style=MAP_STYLE, **kw)
            if overlay:
                Scatter = go.Scattermap if hasattr(go, "Scattermap") else go.Scattermapbox
                for kname in [k for k in BIKE_STYLE if k in kinds]:
                    lons, lats = [], []
                    for gname, y, lines in bike_segs:
                        if gname != kname or (np.isfinite(y) and y > ymax): continue
                        for ln in lines:
                            lons += [p[0] for p in ln] + [None]; lats += [p[1] for p in ln] + [None]
                    col, w, lab = BIKE_STYLE[kname]; fig.add_trace(Scatter(lon=lons, lat=lats, mode="lines", line=dict(color=col, width=w), name=lab, hoverinfo="skip"))
            if show_br and branch_df is not None:
                for tr in branch_traces(branch_df, br_metric): fig.add_trace(tr)
            fig.update_layout(height=620, margin=dict(l=0, r=0, t=30, b=0), legend=dict(orientation="h", y=-0.02), coloraxis_colorbar=dict(title=""))
            with container: show(fig)

        for i, cont in enumerate(mp_vars):
            v = var_select("Colour the tracts by", ["bike_density_total_end2022", "NoCar"][i] if i < 2 else "lib_pc1", f"map{i}", cont) if two else var_select("Colour the tracts by", "lib_pc1", "map0", cont)
            draw(v, cont)
        st.caption(T.MAPS_NOTE)

# ------------------------------------------------------------------ Find your tract
with tab_find:
    st.subheader("Find your census tract")
    st.markdown(T.FIND_INTRO)
    PURPLE, TEAL = "#8a5fb3", "#2f8f83"
    st.session_state.setdefault("tract_geoid", None); st.session_state.setdefault("tract_matched", ""); st.session_state.setdefault("last_pick", None)
    boston_ids = set(cs["GEOID"])

    with st.form("address_form"):
        addr = st.text_input("Street address", placeholder="e.g. 700 Boylston St, Boston, MA")
        submitted = st.form_submit_button("Find my tract")
    st.caption(T.FIND_PRIVACY)
    if submitted:
        res = tf.geocode(addr)
        if not res["ok"]:
            st.error(res["message"])
        else:
            gid = res.get("geoid")
            if gid not in boston_ids: gid = tf.tract_at_point(tract_geo, res.get("lon"), res.get("lat"))          # fall back to our own tract boundaries
            if gid in boston_ids:
                st.session_state["tract_geoid"], st.session_state["tract_matched"] = gid, res["matched"]
            else:
                st.warning(f"Matched \"{res['matched']}\", but it is not in one of the 195 Boston tracts used in this project (it may be in Cambridge, Chelsea, Brookline or another town).")
    with st.expander("Or pick a tract number instead"):
        pick = st.selectbox("Census tract (GEOID)", sorted(boston_ids), index=None, placeholder="Choose a tract")
        if pick and pick != st.session_state["last_pick"]:
            st.session_state["tract_geoid"], st.session_state["tract_matched"], st.session_state["last_pick"] = pick, "", pick

    geoid = st.session_state["tract_geoid"]
    if geoid is None:
        st.info("Enter an address above to get started.")
    else:
        row = cs[cs["GEOID"] == geoid].iloc[0]
        st.success(f"Census tract {geoid}" + (f"  (address matched: {st.session_state['tract_matched']})" if st.session_state["tract_matched"] else ""))
        bike_opts = GROUPS["Bike infrastructure"]
        bv = st.selectbox("Bike infrastructure measure", bike_opts, index=bike_opts.index("bike_density_total_end2022") if "bike_density_total_end2022" in bike_opts else 0, format_func=core.label, key="find_bike")

        SHOW = [("Bike infrastructure", [bv]), ("Demographics", [c for c in ["NoCar", "Poverty150", "Minority", "Over65", "Under17", "log_pop_density"] if c in cs.columns]),
                ("Library", [c for c in ["dist_nearest_branch_km", "lib_pc1", "lib_programs_wsum_pre"] if c in cs.columns]), ("Health (CDC PLACES)", [c for c in core.HEALTH if c in cs.columns])]
        GCOL = {"Bike infrastructure": ORANGE, "Demographics": BLUE, "Library": PURPLE, "Health (CDC PLACES)": TEAL}
        recs = [dict(group=g, var=v, label=core.label(v), value=row[v], pct=tf.percentile_rank(cs[v], row[v])) for g, vs in SHOW for v in vs]
        R = pd.DataFrame(recs).dropna(subset=["pct"])

        left, right = st.columns([2, 3])
        with left:
            if tract_geo is not None:
                ctr = tf.tract_center(tract_geo, geoid) or (42.32, -71.08)
                dm = pd.DataFrame({"GEOID": cs["GEOID"], "which": np.where(cs["GEOID"] == geoid, "Your tract", "Other Boston tracts")})
                kw = dict(geojson=tract_geo, locations="GEOID", featureidkey="properties.GEOID", color="which", color_discrete_map={"Your tract": ORANGE, "Other Boston tracts": "#d9d9d9"},
                          opacity=0.8, zoom=12.2, center={"lat": ctr[0], "lon": ctr[1]}, hover_name="GEOID")
                fig = px.choropleth_map(dm, map_style=MAP_STYLE, **kw) if NEW_MAPS else px.choropleth_mapbox(dm, mapbox_style=MAP_STYLE, **kw)
                if branch_df is not None:
                    for tr in branch_traces(branch_df, "programs"): fig.add_trace(tr)
                fig.update_layout(height=460, margin=dict(l=0, r=0, t=10, b=0), legend=dict(orientation="h", y=-0.02, title=""))
                show(fig)
            else:
                st.warning("Map files not found. Run `python prepare_app_data.py` once to create the tract map.")
        with right:
            t = R.iloc[::-1]
            fig = go.Figure(go.Bar(x=t["pct"], y=t["label"], orientation="h", marker_color=[GCOL[g] for g in t["group"]], text=t["pct"].round(0).astype(int).astype(str), textposition="outside",
                                   customdata=t["value"], hovertemplate="%{y}<br>this tract: %{customdata:.2f}<br>percentile: %{x:.0f}<extra></extra>", cliponaxis=False))
            fig.add_vline(x=50, line_dash="dash", line_color=GREY)
            fig.update_layout(title="Where this tract falls among Boston's tracts (orange = bike, blue = demographics, purple = library, green = health)", xaxis=dict(range=[0, 108], title="Percentile (50 = the middle tract; 100 = highest in Boston)"))
            show(style(fig, max(380, 60 + 24 * len(t))))

        st.markdown("**In plain words**")
        for v in [bv, "NoCar", "Poverty150", "dist_nearest_branch_km", "lib_pc1"]:
            if v in cs.columns: st.markdown("- " + tf.phrase(core.label(v), tf.percentile_rank(cs[v], row[v])))
        st.caption(T.FIND_PERCENTILE_NOTE)

        st.markdown("### How bike infrastructure relates to health across Boston")
        hv_list = [c for c in core.HEALTH if c in cs.columns]
        rho = pd.Series({h: cs[[bv, h]].dropna().corr(method="spearman").iloc[0, 1] for h in hv_list}).sort_values()
        h1, h2 = st.columns([2, 3])
        with h1:
            fig = go.Figure(go.Bar(x=rho.values, y=[core.label(h) for h in rho.index], orientation="h", marker_color=[TEAL if v >= 0 else BLUE for v in rho.values],
                                   hovertemplate="%{y}<br>Spearman rho = %{x:.2f}<extra></extra>"))
            fig.add_vline(x=0, line_color=GREY)
            fig.update_layout(title=f"Rank correlation of every health outcome with: {core.label(bv)}", xaxis=dict(range=[-1, 1], title="Spearman rho (0 = no relationship)"))
            show(style(fig, 420))
        with h2:
            hv = st.selectbox("Health outcome to plot", hv_list, format_func=core.label, key="find_health")
            d = cs[["GEOID", bv, hv]].dropna()
            fig = px.scatter(d, x=bv, y=hv, hover_name="GEOID", opacity=0.55, labels={bv: core.label(bv), hv: core.label(hv)}, color_discrete_sequence=[BLUE])
            if pd.notna(row[bv]) and pd.notna(row[hv]):
                fig.add_trace(go.Scatter(x=[row[bv]], y=[row[hv]], mode="markers", marker=dict(size=14, color=ORANGE, line=dict(color="white", width=1.5)), name="Your tract", hoverinfo="skip"))
            fig.update_layout(title=f"Each dot is a tract (rho = {rho[hv]:.2f})", showlegend=False)
            show(style(fig, 380))
        st.caption(T.FIND_HEALTH_NOTE)

# ------------------------------------------------------------------ Build a model
RESP = {"Library programs (Poisson, log link)": ("poisson", "lib_programs_wsum_pre", "lib_programs_wsum", "library programs"),
        "Library use index, PC1 (Gaussian, identity link)": ("gaussian", "lib_pc1", "lib_pc1", "library use (PC1)")}

@st.cache_data(show_spinner="Fitting model...")
def fit_cached(dataset, family, ycol, controls, bike, nocar, inter, fe, rec):
    d = cs if dataset == "cross" else get_panel(rec)[0]
    return core.run_model(d, family, ycol, list(controls), list(bike), nocar, inter, dataset=dataset, fe=fe)

@st.cache_data(show_spinner="Cross-validating (a few seconds)...")
def cv_cached(dataset, family, ycol, controls, bike, nocar, inter, rec):
    d = cs if dataset == "cross" else get_panel(rec)[0]
    return core.cross_validate(d, family, ycol, list(controls), list(bike), nocar, inter, dataset=dataset)

def forest(tab, family, title, height=None):
    t = tab.iloc[::-1]; ref = 1 if family == "poisson" else 0
    fig = go.Figure(go.Scatter(x=t["effect"], y=t["label"], mode="markers", marker=dict(size=9, color=[ORANGE if k in ("bike", "nocar", "interaction") else BLUE for k in t["kind"]]),
                               error_x=dict(type="data", symmetric=False, array=t["hi"] - t["effect"], arrayminus=t["effect"] - t["lo"], color=GREY), hovertemplate="%{y}<br>%{x:.3f}<extra></extra>"))
    fig.add_vline(x=ref, line_dash="dash", line_color=GREY)
    fig.update_layout(title=title, xaxis_title="rate ratio per +1 SD (1 = no association)" if family == "poisson" else "change in library PC1 (SD units) per +1 SD (0 = no association)")
    return style(fig, height or max(300, 60 + 38 * len(t)))

with tab_models:
    st.subheader("Build your own model")
    st.markdown(T.MODEL_INTRO)
    L, R = st.columns([1, 2])
    with L:
        dsel = st.radio("Dataset", ["One row per tract (195 tracts)", "Quarterly panel (tract x quarter, pre-pandemic)"]); dataset = "cross" if dsel.startswith("One") else "panel"
        rsel = st.radio("What to predict", list(RESP)); family, ycs, ypn, ylabel = RESP[rsel]; ycol = ycs if dataset == "cross" else ypn
        bound = st.radio("Bike measure", ["lower bound (in place by end of 2022)", "upper bound (whole current network)"], disabled=dataset == "panel", help="The panel always uses the lagged stock.")
        by_type = st.radio("Bike detail", ["total density", "by facility type"]).startswith("by")
        optional = [c for c in core.DEFAULT_CONTROLS + ["CostBurdenedHousing"] + core.HEALTH + core.RACE if c in cs.columns or c in ("log_pop_density", "log_dist_branch")]
        controls = st.multiselect("Control variables", optional, default=core.DEFAULT_CONTROLS, format_func=core.label)
        nocar = st.checkbox("Include NoCar (% households with no vehicle)", value=True); inter = st.checkbox("Let the bike effect depend on NoCar (interaction)", value=False, disabled=not nocar)
        fe = rec = False
        if dataset == "panel":
            fe = st.checkbox("Tract fixed effects (compare each tract with itself over time)", value=False); rec = st.checkbox("Include the two recovery quarters", value=False)
        bk = core.bike_columns(dataset, "lower" if bound.startswith("lower") else "upper", by_type)
    with R:
        if not controls and not nocar and not bk: st.info("Pick at least one variable.")
        else:
            res = fit_cached(dataset, family, ycol, tuple(controls), tuple(bk), nocar, inter, fe, rec)
            for n in res.notes: st.info(n)
            m1, m2, m3 = st.columns(3); m1.metric("Rows used", f"{res.n:,}"); m2.metric("Share of deviance explained (in-sample)", f"{res.dev_explained:.0%}")
            m3.metric("Dispersion" if family == "poisson" else "Residual variance", f"{res.dispersion:.2f}", help=T.DISPERSION_HELP)
            show_ctrl = st.checkbox("Show control variables in the chart", value=False)
            t = res.table[res.table.kind.isin(["bike", "nocar", "interaction"] + (["control"] if show_ctrl else []))]
            show(forest(t, family, "Estimated associations (95% intervals)"))
            st.markdown("**In plain language**")
            for s in core.interpret(res, ylabel): st.markdown("- " + s)
            if res.combos is not None:
                st.markdown("**Bike effect at different levels of NoCar** (the interaction makes the bike effect change with NoCar)")
                cb = res.combos.copy(); cb["effect"] = cb["effect"].round(3); cb["95% interval"] = cb["lo"].round(3).astype(str) + " to " + cb["hi"].round(3).astype(str)
                st.dataframe(cb[["bike_term", "nocar_level", "effect", "95% interval"]].rename(columns={"bike_term": "bike measure", "nocar_level": "NoCar level (SDs from average)", "effect": "rate ratio" if family == "poisson" else "change in PC1"}), hide_index=True)
            with st.expander("Full coefficient table"):
                tt = res.table.copy(); tt["95% interval"] = tt["lo"].round(3).astype(str) + " to " + tt["hi"].round(3).astype(str); tt["p-value"] = tt["p"].map(lambda p: "<0.001" if p < 0.001 else f"{p:.3f}")
                tt["1 SD in original units"] = tt["sd_raw"].round(2)
                st.dataframe(tt[["label", "effect", "95% interval", "p-value", "1 SD in original units"]].rename(columns={"label": "variable", "effect": "rate ratio" if family == "poisson" else "change in PC1"}).round(3), hide_index=True)
            if fe: st.caption("Tract fixed-effects models cannot be cross-validated on new tracts, so the prediction check is skipped.")
            elif st.button("Check how well this model predicts held-out tracts (cross-validation)"):
                cv = cv_cached(dataset, family, ycol, tuple(controls), tuple(bk), nocar, inter, rec)
                st.success(f"Out-of-sample share of deviance explained (D2) = **{cv['d2']:.2f}**: compared with a model that ignores all of these variables, this model's prediction error on tracts it had not seen is about {cv['d2'] * 100:.0f}% smaller. "
                           "(0 = no better than ignoring the variables; negative = worse.)")

# ------------------------------------------------------------------ Main result
with tab_result:
    st.subheader("Main statistical result")
    st.markdown(T.RESULT_INTRO)
    analyses = [("Cross-section, lower bound", "cross", "lower", False), ("Cross-section, upper bound", "cross", "upper", False), ("Quarterly panel, pooled", "panel", "lower", False), ("Quarterly panel, within-tract only", "panel", "lower", True)]
    rows, figs = [], make_subplots(rows=1, cols=2, subplot_titles=["Library programs (rate ratio; 1 = no association)", "Library use index PC1 (change in SD; 0 = no association)"], horizontal_spacing=0.18)
    fits = {}
    for ai, (aname, ds, bd, fe_) in enumerate(analyses):
        for ci, (rname, (fam, ycs, ypn, ylabel)) in enumerate(RESP.items()):
            bk_ = core.bike_columns(ds, bd, False); r_ = fit_cached(ds, fam, ycs if ds == "cross" else ypn, tuple(core.DEFAULT_CONTROLS), tuple(bk_), True, False, fe_, False); fits[(aname, fam)] = r_
            for term_kind, tname in [("bike", "Bike density"), ("nocar", "NoCar")]:
                tt = r_.table[r_.table.kind == term_kind]
                if tt.empty: continue
                x = tt.iloc[0]; rows.append({"Analysis": aname, "Outcome": ylabel, "Predictor": tname, "Effect (per +1 SD)": round(x.effect, 3), "95% interval": f"{x.lo:.3f} to {x.hi:.3f}", "p-value": "<0.001" if x.p < 0.001 else f"{x.p:.3f}"})
                figs.add_trace(go.Scatter(x=[x.effect], y=[f"{tname} | {aname}"], mode="markers", marker=dict(size=10, color=ORANGE if term_kind == "bike" else BLUE), showlegend=False,
                                          error_x=dict(type="data", symmetric=False, array=[x.hi - x.effect], arrayminus=[x.effect - x.lo], color=GREY), hovertemplate="%{y}<br>%{x:.3f}<extra></extra>"), row=1, col=ci + 1)
    figs.add_vline(x=1, line_dash="dash", line_color=GREY, row=1, col=1); figs.add_vline(x=0, line_dash="dash", line_color=GREY, row=1, col=2)
    figs.update_yaxes(autorange="reversed"); show(style(figs, 520))
    cv_c = cv_cached("cross", "poisson", "lib_programs_wsum_pre", tuple(core.DEFAULT_CONTROLS), tuple(core.bike_columns("cross", "lower", False)), True, False, False)
    cv_g = cv_cached("cross", "gaussian", "lib_pc1", tuple(core.DEFAULT_CONTROLS), tuple(core.bike_columns("cross", "lower", False)), True, False, False)
    st.dataframe(pd.DataFrame(rows), hide_index=True)
    st.caption(f"Held-out prediction check (cross-section, lower bound): the model explains about {cv_c['d2']:.0%} (programs) and {cv_g['d2']:.0%} (library index) of out-of-sample deviance compared with ignoring all predictors.")
    st.subheader("Plain-language interpretation")
    def more_less(eff, kind):          # "13% more" / "0.12 SD higher" from a rate ratio or a PC1 change
        if kind == "poisson": return f"{abs(eff - 1) * 100:.0f}% {'more' if eff >= 1 else 'fewer'}"
        return f"{abs(eff):.2f} SD {'higher' if eff >= 0 else 'lower'}"
    def clear(x, ref): return x.lo > ref or x.hi < ref
    b_cs = fits[("Cross-section, lower bound", "poisson")].table.query("kind == 'bike'").iloc[0]; b_cs_g = fits[("Cross-section, lower bound", "gaussian")].table.query("kind == 'bike'").iloc[0]
    n_cs = fits[("Cross-section, lower bound", "poisson")].table.query("kind == 'nocar'").iloc[0]
    b_fe = fits[("Quarterly panel, within-tract only", "gaussian")].table.query("kind == 'bike'").iloc[0]; b_fe_p = fits[("Quarterly panel, within-tract only", "poisson")].table.query("kind == 'bike'").iloc[0]
    between = (f"**Between tracts.** Comparing tracts that are similar in density, poverty, age, demographics and distance to a branch, a tract with 1 SD more bike infrastructure has about "
               f"**{more_less(b_cs.effect, 'poisson')}** expected library programs (95% interval {(b_cs.lo - 1) * 100:+.0f}% to {(b_cs.hi - 1) * 100:+.0f}%) and a library-use score about **{more_less(b_cs_g.effect, 'gaussian')}** "
               f"({b_cs_g.lo:+.2f} to {b_cs_g.hi:+.2f}). A tract with 1 SD more car-free households has about {more_less(n_cs.effect, 'poisson')} expected library programs. "
               + ("" if clear(b_cs, 1) else "The interval for bike infrastructure includes no difference, so this is not a clear association."))
    within_clear = clear(b_fe, 0) or clear(b_fe_p, 1)
    within = (f"**Within a tract over time.** Comparing each tract only with itself, +1 SD of bike infrastructure goes with a library-use score change of **{b_fe.effect:+.2f} SD** (95% interval {b_fe.lo:+.2f} to {b_fe.hi:+.2f}) "
              f"and {more_less(b_fe_p.effect, 'poisson')} expected library programs ({(b_fe_p.lo - 1) * 100:+.0f}% to {(b_fe_p.hi - 1) * 100:+.0f}%). Here 1 SD is the spread across all tracts and quarters, which is larger than the change most tracts "
              f"actually experienced, so read it as a scale, not a typical change. "
              + ("At least one of these intervals excludes no association, so some within-tract association is visible." if within_clear else
                 "Both intervals include no association, so the data do not show a clear within-tract link; because bike infrastructure changes slowly, a modest one cannot be ruled out."))
    st.info(between + "\n\n" + within + "\n\n**Putting them together.** The more the within-tract result differs from the between-tract one, the more the pattern reflects *which* tracts have bike infrastructure rather than changes over time.")
    st.warning(T.RESULT_CAUTION)

# ------------------------------------------------------------------ Limitations
with tab_limits:
    st.subheader("Limitations and cautions")
    for grp_name, items in T.LIMITATIONS.items():
        st.markdown(f"**{grp_name}**"); st.markdown("\n".join("- " + x for x in items))
