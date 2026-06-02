"""
System A: Temporal Analysis Dashboard
Brushing & Linking via shared interval selection on Hour axis.
Views: (1) Stacked bar chart – casualty count by hour, colour = severity
           + selected-count overlay label
       (2) Toggle view – "Points" (jittered scatter) / "Density" (2D binned heatmap)
       (3) Monthly casualty trend line chart (linked to hour brush)
       (4) Day-of-week stacked bar chart (linked to hour brush)
"""

import warnings
import numpy as np
import pandas as pd
import altair as alt

warnings.filterwarnings("ignore", message="Automatically deduplicated")

# ── Data loading & preprocessing ──────────────────────────────────────
df = pd.read_csv("traffic_road_accident.csv")

severity_map = {1: "Fatal", 2: "Serious", 3: "Slight"}
sex_map = {1: "Male", 2: "Female"}

df["Severity"] = df["Casualty Severity"].map(severity_map)
df["Sex"] = df["Sex of Casualty"].map(sex_map)
df["Age"] = df["Age of Casualty"]
df["Hour"] = df["Time (24hr)"] // 100  # e.g. 855 → 8, 1500 → 15

# Add jitter to reduce overplotting in scatter plot
np.random.seed(42)
df["Hour_jitter"] = df["Hour"] + np.random.uniform(-0.35, 0.35, len(df))
df["Age_jitter"] = df["Age"] + np.random.uniform(-0.8, 0.8, len(df))

# Date-based columns for monthly / day-of-week views
df["Date"] = pd.to_datetime(df["Accident Date"], dayfirst=True)
df["Month_Name"] = df["Date"].dt.strftime("%b")
df["DayOfWeek"] = df["Date"].dt.day_name()

# ── Shared selection & params ─────────────────────────────────────────
# Binned x on the bar chart makes the brush snap to whole-hour edges
brush = alt.selection_interval(name="hour_brush", encodings=["x"])

view_mode = alt.param(
    name="view_mode",
    bind=alt.binding_radio(
        options=["Points", "Density"],
        name="Lower View: ",
    ),
    value="Points",
)

severity_order = ["Fatal", "Serious", "Slight"]
severity_color = alt.Color(
    "Severity:N",
    scale=alt.Scale(
        domain=severity_order,
        range=["#d62728", "#ff7f0e", "#2ca02c"],
    ),
    legend=alt.Legend(title="Severity"),
)

# ── View 1: Stacked bar chart (binned hours for snap) ────────────────
bar_marks = (
    alt.Chart(df)
    .mark_bar()
    .encode(
        x=alt.X("Hour:Q", bin=alt.Bin(step=1),
                 title="Hour of Day",
                 axis=alt.Axis(labelAngle=0)),
        y=alt.Y("count():Q", title="Number of Casualties", stack="zero"),
        color=alt.condition(brush, severity_color, alt.value("lightgray")),
        order=alt.Order("Severity:N", sort="descending"),
        tooltip=[
            alt.Tooltip("Hour:Q", title="Hour"),
            alt.Tooltip("Severity:N"),
            alt.Tooltip("count():Q", title="Count"),
        ],
    )
)

# Overlay: show selected-range total when a brush is active
selected_label = (
    alt.Chart(df)
    .transform_filter(brush)
    .transform_aggregate(total="count()")
    .transform_calculate(
        label="isValid(hour_brush.Hour) "
              "? 'Selected: ' + datum.total + ' casualties' "
              ": ''"
    )
    .mark_text(align="right", baseline="top", fontSize=14,
               fontWeight="bold", dy=8, dx=-5)
    .encode(
        text="label:N",
        x=alt.value(695),
        y=alt.value(5),
        color=alt.value("#d62728"),
    )
)

bar = (
    (bar_marks + selected_label)
    .properties(width=700, height=250,
                title="Casualty Count by Hour of Day")
    .add_params(brush)
)

# ── View 2a: Scatter (Points mode) ───────────────────────────────────
scatter_points = (
    alt.Chart(df)
    .transform_filter("view_mode == 'Points'")
    .mark_circle(size=40)
    .encode(
        x=alt.X("Hour_jitter:Q", title="Hour of Day",
                 scale=alt.Scale(domain=[-0.5, 23.5]),
                 axis=alt.Axis(tickCount=24, labelAngle=0)),
        y=alt.Y("Age_jitter:Q", title="Age of Casualty",
                 scale=alt.Scale(domain=[0, 100])),
        color=alt.condition(brush, severity_color, alt.value("lightgray")),
        opacity=alt.condition(brush, alt.value(0.7), alt.value(0.1)),
        shape=alt.Shape("Sex:N", legend=alt.Legend(title="Sex")),
        tooltip=[
            alt.Tooltip("Hour:Q", title="Hour"),
            alt.Tooltip("Age:Q", title="Age"),
            alt.Tooltip("Severity:N"),
            alt.Tooltip("Sex:N"),
        ],
    )
)

# ── View 2b: 2-D binned heatmap (Density mode) ──────────────────────
scatter_density = (
    alt.Chart(df)
    .transform_filter("view_mode == 'Density'")
    .mark_rect()
    .encode(
        x=alt.X("Hour:Q", bin=alt.Bin(step=1),
                 title="Hour of Day",
                 scale=alt.Scale(domain=[-0.5, 23.5]),
                 axis=alt.Axis(tickCount=24, labelAngle=0)),
        y=alt.Y("Age:Q", bin=alt.Bin(step=5),
                 title="Age of Casualty",
                 scale=alt.Scale(domain=[0, 100])),
        color=alt.condition(
            brush,
            alt.Color("count():Q",
                      scale=alt.Scale(scheme="blues"),
                      legend=alt.Legend(title="Density")),
            alt.value("lightgray"),
        ),
        tooltip=[
            alt.Tooltip("Hour:Q", title="Hour (bin)"),
            alt.Tooltip("Age:Q", title="Age (bin)"),
            alt.Tooltip("count():Q", title="Count"),
        ],
    )
)

lower_view = (
    (scatter_points + scatter_density)
    .properties(width=700, height=300,
                title="Age vs Hour of Day (toggle Points / Density)")
    .add_params(view_mode)
)

# ── Selection status text ─────────────────────────────────────────────
status_expr = (
    "isValid(hour_brush.Hour) "
    "? 'Selection: Hours ' + floor(hour_brush.Hour[0]) "
    "+ ' to ' + floor(hour_brush.Hour[1]) "
    ": 'Selection: none  (drag on the bar chart to brush a time range)'"
)

status = (
    alt.Chart(pd.DataFrame({"_": [""]}))
    .transform_calculate(label=status_expr)
    .mark_text(fontSize=13, align="left", baseline="middle", fontStyle="italic")
    .encode(text="label:N", x=alt.value(5), y=alt.value(12), color=alt.value("#444"))
    .properties(width=700, height=25)
)

# ── View 3: Monthly casualty trend line ───────────────────────────────
month_order = ["Jan", "Feb", "Mar", "Apr", "May", "Jun",
               "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]

monthly_line = (
    alt.Chart(df)
    .mark_line(point=True, strokeWidth=2)
    .encode(
        x=alt.X("Month_Name:O", title="Month", sort=month_order,
                 axis=alt.Axis(labelAngle=0)),
        y=alt.Y("count():Q", title="Number of Casualties"),
        color=alt.condition(brush, severity_color, alt.value("lightgray")),
        tooltip=[
            alt.Tooltip("Month_Name:O", title="Month"),
            alt.Tooltip("Severity:N"),
            alt.Tooltip("count():Q", title="Count"),
        ],
    )
    .properties(width=340, height=220,
                title="Monthly Casualty Trend by Severity")
)

# ── View 4: Day-of-week stacked bar chart ─────────────────────────────
dow_order = ["Monday", "Tuesday", "Wednesday", "Thursday",
             "Friday", "Saturday", "Sunday"]

dow_bar = (
    alt.Chart(df)
    .mark_bar()
    .encode(
        x=alt.X("DayOfWeek:N", title="Day of Week", sort=dow_order,
                 axis=alt.Axis(labelAngle=-30)),
        y=alt.Y("count():Q", title="Number of Casualties", stack="zero"),
        color=alt.condition(brush, severity_color, alt.value("lightgray")),
        order=alt.Order("Severity:N", sort="descending"),
        tooltip=[
            alt.Tooltip("DayOfWeek:N", title="Day"),
            alt.Tooltip("Severity:N"),
            alt.Tooltip("count():Q", title="Count"),
        ],
    )
    .properties(width=340, height=220,
                title="Casualties by Day of Week")
)

temporal_row = (monthly_line | dow_bar)

# ── Compose & save ────────────────────────────────────────────────────
chart = (bar & lower_view & temporal_row & status).resolve_scale(color="shared").properties(
    title=alt.Title(
        "System A: Temporal Analysis Dashboard",
        anchor="middle",
        subtitle=[
            "Drag on bar chart to brush a time range (snaps to hour bins).",
            "Double-click to reset. Use radio button to toggle Points / Density view.",
            "Bottom row: monthly trend & day-of-week charts also respond to the hour brush.",
        ],
    )
)

chart.save("system_a.html")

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
  <h1>System A: Temporal Analysis Dashboard</h1>
  <div class="info-box">
    <strong>How to interact:</strong> Drag on the bar chart to brush a time range (snaps to hour bins).
    Double-click to reset. Use the radio button to toggle between <em>Points</em> and <em>Density</em> view.
    The monthly trend line and day-of-week bar (bottom row) also respond to the hour brush.
  </div>
</div>
"""

with open("system_a.html", "r", encoding="utf-8") as _f:
    _html = _f.read()
_html = _html.replace("<body>", "<body>" + _STYLE, 1)
with open("system_a.html", "w", encoding="utf-8") as _f:
    _f.write(_html)

print("system_a.html saved - open in browser to interact.")
