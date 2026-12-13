"""ALL of the app's fixed wording lives here. Text that contains numbers computed from the models (the plain-language
interpretation under 'Main result' and in 'Build a model') is written in app.py because it fills in the live results."""

TITLE = "The Interaction Between Bike Infrastructure, Community Well-Being, and the Use of Public Resources across Boston Neighborhoods"

INTRO = ("The project explores how bike infrastructure, neighborhood demographics and health, and public library use "
         "relate to each other across the 195 census tracts in Boston (Suffolk County). It uses data from CDC PLACES (2025), the American Community Survey and CDC Social Vulnerability Index (2022), "
         "the City of Boston's bike infrastructure files, and Boston Public Library branch reports (fiscal years 2017 to 2022). "
         "Use the different tabs to view the data, find your own tract, explore maps, build your own model, and read the main result and the project's limits.")

# About the data
ABOUT_QUESTION = ("Do tracts with more bike infrastructure also have more library use (programs, visitors, items checked out, reach) once population density, walking proximity to local library branches, "
                  "and the demographics of the tract are accounted for? Does the link still show up when we follow each tract over time, or only when we compare different tracts with each other?")

SOURCES = {
    "Source": ["CDC PLACES 2025", "ACS 2022 / CDC Social Vulnerability Index", "City of Boston bike infrastructure", "Boston Public Library branch reports (FY17 to FY22)"],
    "Information": ["Tract-level health estimates (insurance, sleep, depression, loneliness, ...)", "Poverty, age, race and ethnicity, housing, households without a vehicle",
                         "Where bike lanes, protected lanes, shared lanes and paths are, and when they were installed", "Programs, attendance, visitors, items checked out and reach for each branch and quarter"],
    "Influence": ["Control variables", "Control variables and the NoCar predictor",
                      "Bike density (km of lane per km2 of land), total and by type; lagged one year in the quarterly panel",
                      "Each branch's use is shared out to tracts with distance-decay weights, so closer branches count more (distance = walking distance along the OpenStreetMap network from the tract's population weighted center)"],
}

ABOUT_DATASETS = ("- **Cross-section**: one row per tract (195 rows). Library values are averages over the pre-pandemic quarters (FY17 Q1 to FY20 Q2). Two bike measures: *lower bound* (lanes in place by end of 2022) and *upper bound* (the whole current network).\n"
                  "- **Time Series**: one row per tract per quarter. Pandemic quarters (FY20 Q3 to FY22 Q2) are removed because closures distort library numbers. Bike density is the stock in place at the end of the previous calendar year.\n"
                  "- **Library use index (PC1)**: the first principal component of the four library measures (programs, visitors, items checked out, reach). Higher = more library use overall - it is scaled so that one unit is one standard deviation.")

# Explore tab
EXPLORE_SCATTER_NOTE = "Spearman rank correlation = {rho:.2f} across {n} tracts. A correlation shows the two move together, but not causation."
EXPLORE_BINNED_NOTE = "Tracts are split into equal-sized groups by the first variable. Points are the group's center with a 95% interval."
EXPLORE_HEATMAP_NOTE = "Spearman rank correlations: +1 means the tracts rank the same way on both variables, -1 means opposite rankings."
EXPLORE_TIME_NOTE = "Each line is the average across the tracts in that third. Pandemic quarters are not in the data. Differences between lines are associations, not effects of building bike lanes."

# Maps tab
MAPS_NOTE = ("Tracts with no data are left blank. Lane colours show facility type. Purple circles are library branches; a larger circle means more use "
             "(average per quarter over the pre-pandemic quarters used in the models).")

# Find your tract 
FIND_INTRO = ("Type a street address in Boston (ex. formatting: 123 Street St) to see which census tract it is in, how that tract compares with the rest of Boston, and how bike infrastructure relates to health outcomes across Boston's tracts. "
              "Only the 195 Boston tracts used in this project are included.")
FIND_PRIVACY = "Your address is sent to the US Census Bureau's public geocoder to find the tract. This app does not store it."
FIND_PERCENTILE_NOTE = "A percentile compares this tract with the other Boston tracts in this project: 90 means the tract is higher than 90% of them. Higher is not better or worse by itself."
FIND_HEALTH_NOTE = ("These are associations across tracts, not effects. Tracts with more bike infrastructure also tend to differ in income, age and density, all of which relate to health, "
                    "so this does not show that bike infrastructure changes health. Where your tract sits (orange dot) shows how it compares with the city, not what would happen if its infrastructure changed.")

# Build a model
MODEL_INTRO = ("Choose what to predict and which variables to include. The app fits a generalized linear model (GLM) live. Every predictor is standardized, so each effect is "
               "per +1 standard deviation of that variable, with other included variables held fixed. Standard errors are robust (clustered by tract in the quarterly data).")
DISPERSION_HELP = ("Poisson: a value near 1 means the Poisson variance assumption fits; larger values mean more scatter than a Poisson model expects, "
                   "which is why robust standard errors are used. Gaussian: the variance of the residuals.")

# Main results
RESULT_INTRO = ("Four pre-specified analyses. Outcomes: **library programs** (Poisson GLM, log link; effects are rate ratios, where 1 means no association) and the **library use index, PC1** "
                "(Gaussian GLM, identity link; effects are changes in SD units, where 0 means no association). Predictors: **bike density** and **NoCar** (share of households with no vehicle). "
                "Controls: population density, poverty, age, share not non-Hispanic White, and distance to the nearest branch. Effects are per +1 SD of the predictor, with 95% intervals from robust standard errors.")
RESULT_CAUTION = ("These are statistical associations in observational data. They do not show that bike lanes cause more (or less) library use, or the reverse. "
                  "Tracts with more bike lanes differ from other tracts in ways the controls cannot fully capture.")

# Limitations (each item is a bullet; the bold lead-in is the headline)
LIMITATIONS = {
    "Design": [
        "**Association, not causation.** Bike lanes are built where people, activity and libraries already are. Controls help but cannot remove every difference between tracts, and anything not measured can still drive both.",
        "**Health variables are not clean controls.** They are included only as optional extras in the model builder, because health may be a result of neighborhood conditions (including library access and bike infrastructure), not only a cause.",
    ],
    "Data": [
        "**Library measures are modeled, not observed per resident.** Branch counts are shared out to tracts with distance-decay weights, so a tract's value depends on how close it is to branches. They are not counts of residents' own use and are not divided by population.",
        "**Distance to the nearest branch is a control.** It is tied to the library measures by construction, and it can absorb part of any bike association that works through easier access. Distances are walking distances along the OpenStreetMap network from population-weighted tract centers, so tracts whose center is far from a street are less reliable.",
        "**Timing.** Library data cover FY2017 to mid-2020 (pre-pandemic). The lower-bound bike measure is the network at the end of 2022 and the upper bound adds later lanes, so the cross-section links earlier library use to later infrastructure. The panel uses a one-year lag of the bike stock, which changes only once a year.",
        "**Pandemic quarters are excluded**, so nothing here describes library use during or right after the closures.",
        "**Bike density measures how much lane there is**, not how good it is, how connected it is or how many people ride. City counter data was unreliable, so use is not properly tracked. Some lanes have no installation date (assumed old in the lower bound), and even the ones that do could have been built OR modified that year.",
        "**Health data are modeled estimates** (CDC PLACES), and census tract boundaries are an arbitrary grouping of people"
    ],
    "Statistics": [
        "**Spatial dependence.** Neighboring tracts resemble each other, so the confidence intervals and p-values are somewhat too narrow.",
        "**Small sample and influential tracts.** There are 195 tracts, and library programs vary far more than a Poisson model expects, so a few tracts can have a large influence. Robust standard errors protect the intervals, not the estimates themselves.",
        "**Within-tract analysis has limited power.** Bike infrastructure changes once a year and most tracts change little, so the within-tract model can detect only large changes. A result near zero means no detectable association, not proof of no effect.",
        "**The NoCar interaction is fragile.** Few tracts combine very high bike density with very low NoCar (or the reverse), so the way the bike association changes with NoCar rests on a small part of the data.",
        "**Results depend on modeling choices** (which controls, which bike measure, log scale, robust standard errors). Use the *Build a model* tab to see how much the answer moves.",
    ],
}
