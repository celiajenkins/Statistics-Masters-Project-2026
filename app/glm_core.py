"""Modeling helpers for the app (no Streamlit in here, so it can be tested on its own).
Same ideas as modeling_glm.ipynb: Poisson (log link) for library programs, Gaussian (identity link) for library PC1,
predictors standardized (effects are per +1 SD), robust standard errors (HC1 cross-section, clustered by tract in the panel)."""
import numpy as np, pandas as pd
import statsmodels.api as sm
from dataclasses import dataclass, field
from sklearn.decomposition import PCA
from sklearn.preprocessing import StandardScaler
from sklearn.model_selection import KFold, GroupKFold
from sklearn.metrics import mean_poisson_deviance, mean_squared_error

SEED = 0
TYPES = ["separated", "bike_lane", "shared_lane", "path"]
TYPE_LABELS = {"total": "total", "separated": "separated / protected", "bike_lane": "painted bike lane", "shared_lane": "shared lane", "path": "shared-use path"}
LIB_CS = ["lib_reach_wsum_pre", "lib_visitors_wsum_pre", "lib_items_checked_out_wsum_pre", "lib_programs_wsum_pre"]
LIB_PANEL = ["lib_reach_wsum", "lib_visitors_wsum", "lib_items_checked_out_wsum", "lib_programs_wsum"]
HEALTH = ["NoHealthInsurance", "BingeDrinking", "HeartDisease", "Depression", "FrequentMentalDistress", "Obesity", "ShortSleep", "Loneliness"]
RACE = ["AfricanAmerican", "Hispanic", "Asian", "NativeAmerican", "PacificIslander", "MixedRace"]
DEFAULT_CONTROLS = ["log_pop_density", "Poverty150", "Over65", "Under17", "Minority", "log_dist_branch"]
LABELS = {
    "log_pop_density": "Population density (log people per km2)", "log_dist_branch": "Distance to nearest branch (log km)", "Poverty150": "% below 150% of poverty line",
    "Over65": "% age 65+", "Under17": "% under 17", "Minority": "% not non-Hispanic White", "NoCar": "% households with no vehicle", "CostBurdenedHousing": "% cost-burdened housing",
    "NoHealthInsurance": "% without health insurance", "BingeDrinking": "% binge drinking", "HeartDisease": "% heart disease", "Depression": "% depression",
    "FrequentMentalDistress": "% frequent mental distress", "Obesity": "% obesity", "ShortSleep": "% short sleep", "Loneliness": "% loneliness",
    "AfricanAmerican": "% Black", "Hispanic": "% Hispanic", "Asian": "% Asian", "NativeAmerican": "% Native American", "PacificIslander": "% Pacific Islander", "MixedRace": "% mixed race",
    "lib_pc1": "Library use index (PC1)", "lib_programs_wsum_pre": "Library programs (pre-pandemic average per quarter)", "lib_reach_wsum_pre": "Library reach (pre-pandemic average)",
    "lib_visitors_wsum_pre": "Library visitors (pre-pandemic average)", "lib_items_checked_out_wsum_pre": "Items checked out (pre-pandemic average)", "dist_nearest_branch_km": "Distance to nearest branch (km)",
    "lib_programs_wsum": "Library programs (per quarter)", "lib_reach_wsum": "Library reach (per quarter)", "lib_visitors_wsum": "Library visitors (per quarter)", "lib_items_checked_out_wsum": "Items checked out (per quarter)",
}
def label(c):
    if c in LABELS: return LABELS[c]
    if c.startswith("bike_density_"):
        core = c[len("bike_density_"):]
        for suf, txt in [("_end2022", " (in place by end of 2022)"), ("_stock", " (lagged stock)")]:
            if core.endswith(suf): core, extra = core[: -len(suf)], txt; break
        else: extra = " (whole network, upper bound)"
        return f"Bike density: {TYPE_LABELS.get(core, core)}{extra}"
    return c.replace("_", " ")

# ------------------------------------------------------------------ loading
def add_derived(d):
    d = d.copy()
    d["GEOID"] = d["GEOID"].astype(str).str.zfill(11)
    d["log_pop_density"] = np.log(d["TotalPopulation"] / d["land_km2"])
    d["log_dist_branch"] = np.log(d["dist_nearest_branch_km"].clip(lower=0.01))
    return d

def library_pc1(d, cols):
    """PC1 of the log1p-standardized library variables; higher = more library use; rescaled to SD 1. Returns the score and the weights."""
    X = np.log1p(d[cols].clip(lower=0)); ok = X.notna().all(axis=1)
    Z = StandardScaler().fit_transform(X[ok]); p = PCA(n_components=1, random_state=SEED).fit(Z)
    w = p.components_[0]; w = w if w.mean() > 0 else -w
    s = Z @ w; s = s / s.std(ddof=0); out = pd.Series(np.nan, index=d.index); out[ok] = s
    return out, dict(zip(cols, w)), float(p.explained_variance_ratio_[0])

def load_cross_section(path):
    d = add_derived(pd.read_csv(path, dtype={"GEOID": str}))
    d["lib_pc1"], d["_w"], d["_share"] = (lambda r: (r[0], None, r[2]))(library_pc1(d, LIB_CS))
    d = d.drop(columns="_w")
    return d

def load_panel(path):
    return add_derived(pd.read_csv(path, dtype={"GEOID": str}))

def panel_sample(panel, include_recovery=False):
    """Pre-pandemic quarters (optionally plus the two recovery quarters); adds library PC1, quarter index, season dummies and a standardized trend."""
    keep = ["pre_pandemic"] + (["recovery"] if include_recovery else [])
    d = panel[panel["period"].isin(keep)].copy()
    d["lib_pc1"], _, _ = library_pc1(d, LIB_PANEL)
    qs = sorted(d["quarter_id"].unique(), key=lambda s: (int(s[2:4]), int(s[5]))); d["t"] = d["quarter_id"].map({q: i for i, q in enumerate(qs)})
    for s in ["Q2", "Q3", "Q4"]: d[f"season_{s}"] = (d["quarter_id"].str[-2:] == s).astype(float)
    d["trend"] = (d["t"] - d["t"].mean()) / d["t"].std(ddof=0)
    return d.reset_index(drop=True), qs

def bike_columns(dataset, bound, by_type):
    names = TYPES if by_type else ["total"]
    if dataset == "panel": return [f"bike_density_{n}_stock" for n in names]
    return [f"bike_density_{n}_end2022" if bound == "lower" else f"bike_density_{n}" for n in names]

# ------------------------------------------------------------------ design matrix and fitting
def design(d, spec, scaler=None):
    cols = list(spec["controls"]) + list(spec["bike"]) + (["NoCar"] if spec["nocar"] else [])
    if scaler is None: scaler = {c: (d[c].mean(), d[c].std(ddof=0) or 1.0) for c in cols}
    Z = pd.DataFrame({c: (d[c] - scaler[c][0]) / scaler[c][1] for c in cols}, index=d.index); X = Z.copy()
    if spec["inter"] and spec["nocar"]:
        for b in spec["bike"]: X[f"{b} x NoCar"] = Z[b] * Z["NoCar"]
    if spec.get("extras"): X = pd.concat([X, d[spec["extras"]]], axis=1)
    if spec.get("fe"): X = pd.concat([X, pd.get_dummies(d["GEOID"], prefix="tract", drop_first=True).astype(float)], axis=1)
    X.insert(0, "const", 1.0)
    return X, scaler

def fit(y, X, family, cluster=None):
    fam = sm.families.Poisson() if family == "poisson" else sm.families.Gaussian()
    m = sm.GLM(y, X, family=fam)
    if cluster is None: return m.fit(cov_type="HC1")
    return m.fit(cov_type="cluster", cov_kwds={"groups": pd.factorize(pd.Series(np.asarray(cluster)))[0]})

@dataclass
class ModelResult:
    family: str; n: int; dispersion: float; dev_explained: float; table: pd.DataFrame; scaler: dict; spec: dict
    combos: pd.DataFrame = None; notes: list = field(default_factory=list); dataset: str = "cross"

def run_model(d, family, ycol, controls, bike, nocar, inter, dataset="cross", fe=False, time_terms=True):
    notes = []
    controls = list(controls)
    if fe and (controls or nocar):
        notes.append("Tract fixed effects absorb anything that does not change over time (controls and NoCar), so those were dropped for this model: it only compares a tract with itself over time.")
        controls, nocar, inter = [], False, False
    extras = (["season_Q2", "season_Q3", "season_Q4", "trend"] if time_terms else []) if dataset == "panel" else []
    spec = dict(controls=controls, bike=list(bike), nocar=nocar, inter=inter and nocar, extras=extras, fe=fe)
    need = controls + list(bike) + (["NoCar"] if nocar else []) + [ycol, "GEOID"]
    d = d.dropna(subset=need).reset_index(drop=True)
    X, scaler = design(d, spec); y = d[ycol].astype(float)
    res = fit(y, X, family, cluster=d["GEOID"] if dataset == "panel" else None)
    ci = res.conf_int(); ci.columns = ["lo", "hi"]; ratio = family == "poisson"; g = np.exp if ratio else (lambda v: v)
    rows = []
    for term in res.params.index:
        if term == "const" or term.startswith("tract_"): continue
        kind = ("interaction" if " x NoCar" in term else "nocar" if term == "NoCar" else "bike" if term in bike else "time" if term in extras else "control")
        lab = label(term.replace(" x NoCar", "")) + (" x NoCar" if kind == "interaction" else "")
        rows.append(dict(term=term, label=lab, kind=kind, effect=g(res.params[term]), lo=g(ci.loc[term, "lo"]), hi=g(ci.loc[term, "hi"]), p=res.pvalues[term],
                         sd_raw=scaler.get(term, (None, np.nan))[1]))
    table = pd.DataFrame(rows)
    combos = None
    if spec["inter"]:
        V = res.cov_params(); out = []
        for b in bike:
            for z in (-1, 0, 1):
                names = [b, f"{b} x NoCar"]; L = np.array([1.0, z]); beta = np.array([res.params[n] for n in names]); S = V.loc[names, names].values
                est = L @ beta; se = float(np.sqrt(L @ S @ L)); out.append(dict(bike_term=label(b), nocar_level=f"{z:+d} SD", effect=g(est), lo=g(est - 1.96 * se), hi=g(est + 1.96 * se)))
        combos = pd.DataFrame(out)
    return ModelResult(family, len(d), float(res.pearson_chi2 / res.df_resid), float(1 - res.deviance / res.null_deviance), table, scaler, spec, combos, notes, dataset)

# ------------------------------------------------------------------ cross-validation
def cross_validate(d, family, ycol, controls, bike, nocar, inter, dataset="cross", n_repeats=3, k=5):
    """Out-of-sample deviance of the chosen model vs. the baseline (intercept only; panel: time terms only). D2 = 1 - model / baseline."""
    extras = ["season_Q2", "season_Q3", "season_Q4", "trend"] if dataset == "panel" else []
    spec = dict(controls=list(controls), bike=list(bike), nocar=nocar, inter=inter and nocar, extras=extras, fe=False)
    base_spec = dict(controls=[], bike=[], nocar=False, inter=False, extras=extras, fe=False)
    need = list(controls) + list(bike) + (["NoCar"] if nocar else []) + [ycol, "GEOID"]; d = d.dropna(subset=need).reset_index(drop=True); y = d[ycol].astype(float)
    f = mean_poisson_deviance if family == "poisson" else mean_squared_error; inv = np.exp if family == "poisson" else (lambda v: v)
    splits = ([list(GroupKFold(k).split(d, groups=d["GEOID"]))] if dataset == "panel" else [list(KFold(k, shuffle=True, random_state=SEED + r).split(d)) for r in range(n_repeats)])
    dm, db = [], []
    for folds in splits:
        pm, pb = np.full(len(d), np.nan), np.full(len(d), np.nan)
        for tr, te in folds:
            for sp, out in ((spec, pm), (base_spec, pb)):
                Xtr, sc = design(d.iloc[tr], sp); Xte, _ = design(d.iloc[te], sp, sc)
                r = fit(y.iloc[tr], Xtr, family); out[te] = np.asarray(inv(Xte.values @ r.params.values))
        if family == "poisson": pm, pb = np.clip(pm, 1e-6, None), np.clip(pb, 1e-6, None)
        dm.append(f(y, pm)); db.append(f(y, pb))
    return dict(model=float(np.mean(dm)), baseline=float(np.mean(db)), d2=float(1 - np.mean(dm) / np.mean(db)))

# ------------------------------------------------------------------ plain-language text
def pct(x): return f"{(x - 1) * 100:+.0f}%"

def interpret(res: ModelResult, ycol_label):
    t = res.table; out = []
    for r in t[t.kind.isin(["bike", "nocar"])].itertuples():
        sd = f"{r.sd_raw:.2f}" if np.isfinite(r.sd_raw) else "?"
        if res.family == "poisson":
            move = "more" if r.effect > 1 else "fewer"; size = f"about {abs(r.effect - 1) * 100:.0f}% {move}"
            ci = f"{pct(r.lo)} to {pct(r.hi)}"; clear = r.lo > 1 or r.hi < 1
        else:
            move = "higher" if r.effect > 0 else "lower"; size = f"about {abs(r.effect):.2f} SD {move}"; ci = f"{r.lo:+.2f} to {r.hi:+.2f} SD"; clear = r.lo > 0 or r.hi < 0
        who = ("when a tract's own value is 1 SD higher than its usual level (1 SD = {sd} in the variable's own units, the spread across all tracts and quarters), it has {size} {y}, comparing each tract only with itself over time ")
        who = who if res.spec.get("fe") else ("a tract that is 1 SD higher (1 SD = {sd} in the variable's own units) has {size} {y}, comparing tracts that are alike on the other variables in the model ")
        out.append(f"**{r.label}**: " + who.format(sd=sd, size=size, y=ycol_label.lower()) + f"(95% interval {ci}). The interval {'does not include' if clear else 'includes'} 'no association', so the data "
                   + ("show an association of this direction." if clear else "do not show a clear association (a modest one cannot be ruled out)."))
    return out
