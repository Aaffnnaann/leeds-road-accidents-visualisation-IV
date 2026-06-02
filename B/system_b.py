"""
System B: Environmental Conditions Dashboard
Brushing & Linking via bidirectional cross-filtering between views.
Views: (1) Heatmap – Weather × Road Surface (colour intensity = count)
       (2) Grouped bar chart – Lighting Condition, count, colour = Severity
       (3) Geographic accident dot map (Easting × Northing) linked to both selections
"""

import pandas as pd
import altair as alt

# ── Data loading & preprocessing ──────────────────────────────────────
df = pd.read_csv("traffic_road_accident.csv")

severity_map = {1: "Fatal", 2: "Serious", 3: "Slight"}
road_surface_map = {1: "Dry", 2: "Wet/Damp", 3: "Snow", 4: "Frost/Ice", 5: "Flood"}
lighting_map = {
    1: "Daylight",
    4: "Darkness: Lit",
    5: "Darkness: Unlit",
    6: "Darkness: No Lighting",
    7: "Darkness: Unknown",
}
weather_map = {
    1: "Fine",
    2: "Rain",
    3: "Snow",
    4: "Fine + Wind",
    5: "Rain + Wind",
    6: "Snow + Wind",
    7: "Fog/Mist",
    8: "Other",
}

df["Severity"] = df["Casualty Severity"].map(severity_map)
df["Road_Surface"] = df["Road Surface"].map(road_surface_map)
df["Lighting"] = df["Lighting Conditions"].map(lighting_map)
df["Weather"] = df["Weather Conditions"].map(weather_map)

# Sort orders
surface_sort = ["Dry", "Wet/Damp", "Snow", "Frost/Ice", "Flood"]
weather_sort = ["Fine", "Rain", "Snow", "Fine + Wind",
                "Rain + Wind", "Snow + Wind", "Fog/Mist", "Other"]

# ── Selections (empty="all", shift-click to multi-select, dblclick to clear) ─
heat_sel = alt.selection_point(
    name="heat_sel", fields=["Weather", "Road_Surface"],
    empty="all", toggle="event.shiftKey", clear="dblclick",
)
bar_sel = alt.selection_point(
    name="bar_sel", fields=["Lighting"],
    empty="all", toggle="event.shiftKey", clear="dblclick",
)

# ── View 1: Heatmap (filtered by bar_sel, parameterised by heat_sel) ─
heatmap_rect = (
    alt.Chart(df)
    .mark_rect()
    .encode(
        x=alt.X("Road_Surface:N", title="Road Surface", sort=surface_sort),
        y=alt.Y("Weather:N", title="Weather Condition", sort=weather_sort),
        color=alt.Color("count():Q",
                        scale=alt.Scale(scheme="orangered"),
                        legend=alt.Legend(title="Count")),
        stroke=alt.condition(heat_sel, alt.value("black"), alt.value("white")),
        strokeWidth=alt.condition(heat_sel, alt.value(3), alt.value(1)),
        tooltip=[
            alt.Tooltip("Weather:N"),
            alt.Tooltip("Road_Surface:N", title="Road Surface"),
            alt.Tooltip("count():Q", title="Count"),
        ],
    )
    .transform_filter(bar_sel)
)

heatmap_text = (
    alt.Chart(df)
    .mark_text(fontSize=10, fontWeight="bold")
    .encode(
        x=alt.X("Road_Surface:N", sort=surface_sort),
        y=alt.Y("Weather:N", sort=weather_sort),
        text="count():Q",
        color=alt.condition(
            "datum['__count'] > 200",
            alt.value("white"),
            alt.value("black"),
        ),
        tooltip=[
            alt.Tooltip("Weather:N"),
            alt.Tooltip("Road_Surface:N", title="Road Surface"),
            alt.Tooltip("count():Q", title="Count"),
        ],
    )
    .transform_filter(bar_sel)
)

heatmap = (
    (heatmap_rect + heatmap_text)
    .properties(width=320, height=300,
                title="Weather \u00d7 Road Surface (click cell to filter)")
    .add_params(heat_sel)
)

# ── View 2: Grouped bar chart (filtered by heat_sel) ─────────────────
severity_domain = ["Fatal", "Serious", "Slight"]
severity_range = ["#d62728", "#ff7f0e", "#2ca02c"]

bars = (
    alt.Chart(df)
    .mark_bar()
    .encode(
        x=alt.X("Severity:N", title=None,
                 sort=severity_domain,
                 axis=alt.Axis(labelAngle=-45)),
        y=alt.Y("count():Q", title="Number of Casualties"),
        color=alt.Color("Severity:N",
                         scale=alt.Scale(domain=severity_domain,
                                         range=severity_range),
                         legend=alt.Legend(title="Severity")),
        column=alt.Column("Lighting:N", title="Lighting Condition",
                          sort=["Daylight", "Darkness: Lit", "Darkness: Unlit",
                                "Darkness: No Lighting", "Darkness: Unknown"],
                          header=alt.Header(labelOrient="bottom", labelAngle=-45)),
        opacity=alt.condition(bar_sel, alt.value(1.0), alt.value(0.3)),
        tooltip=[
            alt.Tooltip("Lighting:N"),
            alt.Tooltip("Severity:N"),
            alt.Tooltip("count():Q", title="Count"),
        ],
    )
    .transform_filter(heat_sel)
    .properties(width=90, height=300,
                title="Casualties by Lighting Condition & Severity (click group to filter)")
    .add_params(bar_sel)
)

# ── Selection status text ─────────────────────────────────────────────
status_expr = (
    "'Selection  |  Heatmap: ' + "
    "(isValid(heat_sel.Weather) "
    "? heat_sel.Weather + ' \u00d7 ' + heat_sel.Road_Surface "
    ": 'none') + "
    "'  |  Lighting: ' + "
    "(isValid(bar_sel.Lighting) "
    "? bar_sel.Lighting "
    ": 'none')"
)

status = (
    alt.Chart(pd.DataFrame({"_": [""]}))
    .transform_calculate(label=status_expr)
    .mark_text(fontSize=13, align="left", baseline="middle", fontStyle="italic")
    .encode(text="label:N", x=alt.value(5), y=alt.value(12), color=alt.value("#444"))
    .properties(width=700, height=25)
)

# ── View 3: Geographic accident dot map ───────────────────────────────
severity_color_b = alt.Color(
    "Severity:N",
    scale=alt.Scale(
        domain=["Fatal", "Serious", "Slight"],
        range=["#d62728", "#ff7f0e", "#2ca02c"],
    ),
    legend=alt.Legend(title="Severity"),
)

accident_map = (
    alt.Chart(df)
    .mark_circle(size=22)
    .encode(
        x=alt.X("Grid Ref\\: Easting:Q", title="",
                 scale=alt.Scale(zero=False),
                 axis=alt.Axis(labels=False, ticks=False,
                               grid=False, domain=False)),
        y=alt.Y("Grid Ref\\: Northing:Q", title="",
                 scale=alt.Scale(zero=False),
                 axis=alt.Axis(labels=False, ticks=False,
                               grid=False, domain=False)),
        color=alt.condition(heat_sel, severity_color_b, alt.value("lightgray")),
        opacity=alt.condition(heat_sel, alt.value(0.75), alt.value(0.08)),
        tooltip=[
            alt.Tooltip("Severity:N"),
            alt.Tooltip("Weather:N"),
            alt.Tooltip("Road_Surface:N", title="Road Surface"),
            alt.Tooltip("Lighting:N"),
            alt.Tooltip("Grid Ref\\: Easting:Q", title="Easting"),
            alt.Tooltip("Grid Ref\\: Northing:Q", title="Northing"),
        ],
    )
    .transform_filter(bar_sel)
    .properties(width=700, height=320,
                title="Accident Locations — colour = Severity "
                      "(filtered by Lighting & Weather/Road selections)")
)

# ── Compose & save ────────────────────────────────────────────────────
chart = ((heatmap | bars) & accident_map & status).properties(
    title=alt.Title(
        "System B: Environmental Conditions Dashboard",
        anchor="middle",
        subtitle=[
            "Click to select, shift-click to multi-select, double-click to reset.",
            "Selecting in one view cross-filters the other.",
            "Map shows accident locations filtered by both selections; colour = Severity.",
        ],
    )
)

chart.save("system_b.html")

# ── Inject custom styling ──────────────────────────────────────────────
_STYLE = """
<style>
  body { background: #f0f4f8; font-family: Arial, sans-serif; margin: 0; padding: 0; }
  #site-header {
    background: #ffffff;
    border-bottom: 3px solid #3498db;
    padding: 24px 40px 20px;
    box-shadow: 0 2px 8px rgba(0,0,0,0.08);
  }
  #site-header .back-btn {
    display: inline-block;
    margin-bottom: 14px;
    color: #3498db;
    text-decoration: none;
    font-size: 13px;
    font-weight: bold;
    letter-spacing: 0.5px;
    transition: color 0.2s;
  }
  #site-header .back-btn:hover { color: #1a6fa8; }
  #site-header h1 {
    background: linear-gradient(90deg, #3498db, #2c3e50);
    -webkit-background-clip: text;
    -webkit-text-fill-color: transparent;
    background-clip: text;
    font-size: 28px;
    font-weight: bold;
    text-transform: uppercase;
    letter-spacing: 2px;
    margin-bottom: 4px;
  }
  .info-box {
    background: linear-gradient(135deg, #eef5ff, #f8f9fa);
    border-left: 4px solid #3498db;
    border-radius: 10px;
    padding: 14px 20px;
    margin: 16px 0 0;
    font-size: 13px;
    color: #2c3e50;
    box-shadow: 0 4px 8px rgba(0,0,0,0.06);
    line-height: 1.6;
  }
  .vega-embed { padding: 24px 40px !important; }
</style>
<div id="site-header">
  <a href="../index.html" class="back-btn">&#8592; Home</a>
  <h1>System B: Environmental Conditions Dashboard</h1>
  <div class="info-box">
    <strong>How to interact:</strong> Click a heatmap cell to filter the bar chart, and click a lighting bar group to filter the heatmap.
    Shift-click to multi-select. Double-click to reset either selection.
    Selecting in one view cross-filters the other (bidirectional).
    The <strong>accident location map</strong> below responds to both selections — showing where accidents happened under chosen weather/road/lighting conditions.
  </div>
</div>
"""

with open("system_b.html", "r", encoding="utf-8") as _f:
    _html = _f.read()
_html = _html.replace("<body>", "<body>" + _STYLE, 1)
with open("system_b.html", "w", encoding="utf-8") as _f:
    _f.write(_html)

print("system_b.html saved - open in browser to interact.")
