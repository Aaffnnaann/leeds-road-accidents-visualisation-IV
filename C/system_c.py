"""
System C: Demographics & Vehicle Dashboard + Generalised Selection
Brushing & Linking via bidirectional point selections.
Generalised selection: Age Band (5) → Age Category (3) via radio button.
Traversal policy: "All Siblings" expands to full category,
                  "Selected Only" keeps single band but shows category context.
Views: (1) Bar chart – Age Band, count, colour = Sex
       (2) Horizontal bar chart – Vehicle Type, count, colour = Casualty Class
       (3) Road Class stacked bar with Age Range sliders
       (4) Accident location dot map linked to Age Band / Vehicle selection
"""

import pandas as pd
import altair as alt

# ── Data loading & preprocessing ──────────────────────────────────────
df = pd.read_csv("traffic_road_accident.csv")

severity_map = {1: "Fatal", 2: "Serious", 3: "Slight"}
casualty_class_map = {1: "Driver/Rider", 2: "Passenger", 3: "Pedestrian"}
sex_map = {1: "Male", 2: "Female"}
vehicle_map = {
    1: "Pedal Cycle", 2: "Motorcycle \u226450cc", 3: "Motorcycle \u2264125cc",
    4: "Motorcycle \u2264500cc", 5: "Motorcycle >500cc", 8: "Taxi",
    9: "Car", 10: "Minibus", 11: "Bus/Coach", 16: "Ridden Horse",
    19: "Van \u22643.5t", 20: "Goods 3.5-7.5t", 21: "Goods \u22657.5t",
    22: "Mobility Scooter", 90: "Other Vehicle", 97: "Motorcycle (unknown)",
}

road_class_map = {1: "Motorway", 2: "A Road", 3: "B Road",
                  4: "C Road", 5: "Unclassified", 6: "Unknown/Other"}

df["Severity"] = df["Casualty Severity"].map(severity_map)
df["Casualty_Class"] = df["Casualty Class"].map(casualty_class_map)
df["Sex"] = df["Sex of Casualty"].map(sex_map)
df["Vehicle_Type"] = df["Type of Vehicle"].map(vehicle_map)
df["Age"] = df["Age of Casualty"]
df["Road_Class"] = df["1st Road Class"].map(road_class_map)

# Age bands (5 groups)
bins = [0, 15, 25, 45, 65, 100]
labels = ["0-15", "16-25", "26-45", "46-65", "66+"]
df["Age_Band"] = pd.cut(df["Age"], bins=bins, labels=labels, right=True)

# Age categories (3 groups – parent level for generalised selection)
cat_map = {"0-15": "Youth", "16-25": "Youth", "26-45": "Prime",
           "46-65": "Prime", "66+": "Elderly"}
df["Age_Category"] = df["Age_Band"].map(cat_map)

# Helper DataFrame for category background shading & labels
bg_df = pd.DataFrame({
    "Age_Band": labels,
    "Age_Category": [cat_map[l] for l in labels],
})

# ── Selections & params ──────────────────────────────────────────────
gen_level = alt.param(
    name="gen_level",
    bind=alt.binding_radio(
        options=["Specific", "General"],
        name="Selection Level: ",
    ),
    value="Specific",
)

traversal = alt.param(
    name="traversal",
    bind=alt.binding_radio(
        options=["All Siblings", "Selected Only"],
        name="Traversal (General): ",
    ),
    value="All Siblings",
)

age_click = alt.selection_point(
    name="age_click", fields=["Age_Band"],
    empty="all", toggle="event.shiftKey", clear="dblclick",
)

veh_click = alt.selection_point(
    name="veh_click", fields=["Vehicle_Type"],
    empty="all", toggle="event.shiftKey", clear="dblclick",
)

# ── Generalised selection expressions ─────────────────────────────────
# Derive parent category from whichever Age_Band is clicked
parent_map = (
    "(age_click.Age_Band == '0-15' || age_click.Age_Band == '16-25' ? 'Youth' : "
    "age_click.Age_Band == '26-45' || age_click.Age_Band == '46-65' ? 'Prime' : 'Elderly')"
)

# Highlight rule:
#   Specific mode OR General + Selected Only  →  match clicked band only
#   General + All Siblings                    →  match entire parent category
age_opacity_expr = (
    f"!isValid(age_click.Age_Band) ? true : "
    f"(gen_level == 'General' && traversal == 'All Siblings' ? "
    f"datum.Age_Category == {parent_map} "
    f": datum.Age_Band == age_click.Age_Band)"
)

# Vehicle filter follows the same rule
vehicle_filter_expr = (
    f"!isValid(age_click.Age_Band) || "
    f"(gen_level == 'General' && traversal == 'All Siblings' ? "
    f"datum.Age_Category == {parent_map} "
    f": datum.Age_Band == age_click.Age_Band)"
)

age_veh_filter_expr = (
    "!isValid(veh_click.Vehicle_Type) || "
    "datum.Vehicle_Type == veh_click.Vehicle_Type"
)

# ── Category background shading (visible only in General mode) ───────
cat_bg = (
    alt.Chart(bg_df)
    .mark_rect()
    .encode(
        x=alt.X("Age_Band:N", sort=labels),
        color=alt.Color(
            "Age_Category:N",
            scale=alt.Scale(
                domain=["Youth", "Prime", "Elderly"],
                range=["#dbe9f6", "#fef0d9", "#d9f0d9"]),
            legend=alt.Legend(title="Age Category")),
        opacity=alt.condition(
            "gen_level == 'General'", alt.value(0.4), alt.value(0.0)),
    )
)

# Category name labels at the top of each band
cat_labels = (
    alt.Chart(bg_df)
    .mark_text(fontSize=10, fontStyle="italic", fontWeight="bold", color="#555")
    .encode(
        x=alt.X("Age_Band:N", sort=labels),
        y=alt.value(10),
        text="Age_Category:N",
        opacity=alt.condition(
            "gen_level == 'General'", alt.value(1.0), alt.value(0.0)),
    )
)

# ── Generalisation status label ──────────────────────────────────────
gen_label = (
    alt.Chart(pd.DataFrame({"_": [""]}))
    .transform_calculate(parent_cat=parent_map)
    .transform_calculate(
        label=(
            "!isValid(age_click.Age_Band) ? '' : "
            "(gen_level == 'General' && traversal == 'All Siblings' ? "
            "'Generalised to: ' + datum.parent_cat + ' (' + "
            "(datum.parent_cat == 'Elderly' ? '1 band' : '2 bands') + ')' : "
            "(gen_level == 'General' ? "
            "'Category: ' + datum.parent_cat + ' (selected band only)' : "
            "''))"
        )
    )
    .mark_text(fontSize=12, align="right", fontWeight="bold",
               fontStyle="italic")
    .encode(
        text="label:N",
        x=alt.value(345),
        y=alt.value(28),
        color=alt.value("#555"),
    )
)

# ── View 1: Age Band bar chart with count labels ─────────────────────
age_bars_marks = (
    alt.Chart(df)
    .transform_filter(age_veh_filter_expr)
    .mark_bar()
    .encode(
        x=alt.X("Age_Band:N", title="Age Band", sort=labels,
                 axis=alt.Axis(labelAngle=0)),
        y=alt.Y("count():Q", title="Number of Casualties"),
        color=alt.Color("Sex:N",
                         scale=alt.Scale(domain=["Male", "Female"],
                                         range=["#1f77b4", "#e377c2"]),
                         legend=alt.Legend(title="Sex")),
        opacity=alt.condition(age_opacity_expr, alt.value(1.0), alt.value(0.2)),
        tooltip=[
            alt.Tooltip("Age_Band:N", title="Age Band"),
            alt.Tooltip("Sex:N"),
            alt.Tooltip("count():Q", title="Count"),
            alt.Tooltip("Age_Category:N", title="Age Category"),
        ],
    )
)

# Count labels on top of each stacked bar segment
age_count_labels = (
    alt.Chart(df)
    .transform_filter(age_veh_filter_expr)
    .mark_text(dy=-6, fontSize=9, fontWeight="bold")
    .encode(
        x=alt.X("Age_Band:N", sort=labels),
        y=alt.Y("count():Q", stack="zero"),
        text="count():Q",
        opacity=alt.condition(age_opacity_expr, alt.value(1.0), alt.value(0.0)),
    )
)

age_bars = (
    (cat_bg + age_bars_marks + age_count_labels + cat_labels + gen_label)
    .properties(width=350, height=350,
                title="Casualties by Age Band (colour = Sex)")
    .add_params(age_click, gen_level, traversal)
)

# ── View 2: Vehicle Type horizontal bar chart ────────────────────────
vehicle_bars = (
    alt.Chart(df)
    .transform_filter(vehicle_filter_expr)
    .mark_bar()
    .encode(
        y=alt.Y("Vehicle_Type:N", title="Vehicle Type",
                 sort="-x"),
        x=alt.X("count():Q", title="Number of Casualties"),
        color=alt.Color("Casualty_Class:N",
                         scale=alt.Scale(
                             domain=["Driver/Rider", "Passenger", "Pedestrian"],
                             range=["#2ca02c", "#ff7f0e", "#9467bd"]),
                         legend=alt.Legend(title="Casualty Class")),
        tooltip=[
            alt.Tooltip("Vehicle_Type:N", title="Vehicle Type"),
            alt.Tooltip("Casualty_Class:N", title="Casualty Class"),
            alt.Tooltip("count():Q", title="Count"),
        ],
    )
    .properties(width=350, height=400,
                title="Casualties by Vehicle Type (colour = Casualty Class)")
    .add_params(veh_click)
)

# ── Selection status text ─────────────────────────────────────────────
status_expr = (
    "'Selection  |  Age Band: ' + "
    "(isValid(age_click.Age_Band) "
    "? age_click.Age_Band + "
    "(gen_level == 'General' ? ' [' + traversal + ']' : '') "
    ": 'none') + "
    "'  |  Vehicle: ' + "
    "(isValid(veh_click.Vehicle_Type) "
    "? veh_click.Vehicle_Type "
    ": 'none')"
)

status = (
    alt.Chart(pd.DataFrame({"_": [""]}))
    .transform_calculate(label=status_expr)
    .mark_text(fontSize=13, align="left", baseline="middle", fontStyle="italic")
    .encode(text="label:N", x=alt.value(5), y=alt.value(12), color=alt.value("#444"))
    .properties(width=700, height=25)
)

# ── View 3: Road Class bar with Age Range sliders ─────────────────────
min_age = alt.param(
    name="min_age",
    bind=alt.binding_range(min=0, max=90, step=5, name="Min Age: "),
    value=0,
)
max_age = alt.param(
    name="max_age",
    bind=alt.binding_range(min=10, max=100, step=5, name="Max Age: "),
    value=100,
)

severity_domain_c = ["Fatal", "Serious", "Slight"]
severity_range_c = ["#d62728", "#ff7f0e", "#2ca02c"]
road_class_order = ["Motorway", "A Road", "B Road", "C Road",
                    "Unclassified", "Unknown/Other"]

road_class_bar = (
    alt.Chart(df)
    .transform_filter("datum.Age >= min_age && datum.Age <= max_age")
    .mark_bar()
    .encode(
        x=alt.X("Road_Class:N", title="Road Class", sort=road_class_order,
                 axis=alt.Axis(labelAngle=-25)),
        y=alt.Y("count():Q", title="Number of Casualties", stack="zero"),
        color=alt.Color("Severity:N",
                         scale=alt.Scale(domain=severity_domain_c,
                                         range=severity_range_c),
                         legend=alt.Legend(title="Severity")),
        order=alt.Order("Severity:N", sort="descending"),
        tooltip=[
            alt.Tooltip("Road_Class:N", title="Road Class"),
            alt.Tooltip("Severity:N"),
            alt.Tooltip("count():Q", title="Count"),
        ],
    )
    .properties(width=350, height=220,
                title="Casualties by Road Class (use Age sliders to filter)")
    .add_params(min_age, max_age)
)

# ── View 4: Accident location dot map ─────────────────────────────────
accident_map_c = (
    alt.Chart(df)
    .transform_filter(vehicle_filter_expr)
    .transform_filter("datum.Age >= min_age && datum.Age <= max_age")
    .mark_circle(size=20)
    .encode(
        x=alt.X("Grid Ref\\: Easting:Q", title="",
                 scale=alt.Scale(zero=False),
                 axis=alt.Axis(labels=False, ticks=False,
                               grid=False, domain=False)),
        y=alt.Y("Grid Ref\\: Northing:Q", title="",
                 scale=alt.Scale(zero=False),
                 axis=alt.Axis(labels=False, ticks=False,
                               grid=False, domain=False)),
        color=alt.Color("Casualty_Class:N",
                         scale=alt.Scale(
                             domain=["Driver/Rider", "Passenger", "Pedestrian"],
                             range=["#2ca02c", "#ff7f0e", "#9467bd"]),
                         legend=alt.Legend(title="Casualty Class")),
        opacity=alt.condition(age_opacity_expr, alt.value(0.8), alt.value(0.07)),
        tooltip=[
            alt.Tooltip("Age:Q", title="Age"),
            alt.Tooltip("Severity:N"),
            alt.Tooltip("Casualty_Class:N", title="Casualty Class"),
            alt.Tooltip("Vehicle_Type:N", title="Vehicle"),
            alt.Tooltip("Road_Class:N", title="Road Class"),
        ],
    )
    .properties(width=350, height=320,
                title="Accident Locations — colour = Casualty Class "
                      "(responds to Age Band & Vehicle selections)")
)

bottom_row = (road_class_bar | accident_map_c)

# ── Compose & save ────────────────────────────────────────────────────
chart = ((age_bars | vehicle_bars) & bottom_row & status).properties(
    title=alt.Title(
        "System C: Demographics & Vehicle Dashboard (with Generalised Selection)",
        anchor="middle",
        subtitle=[
            "Click to select, shift-click to multi-select, double-click to reset.",
            "Selection Level: Specific = single band, General = shows category grouping.",
            "Traversal (General only): All Siblings = full category, "
            "Selected Only = one band with context.",
            "Use Age sliders to filter Road Class chart & location map.",
        ],
    )
)

chart.save("system_c.html")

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
  <h1>System C: Demographics &amp; Vehicle Dashboard</h1>
  <div class="info-box">
    <strong>How to interact:</strong> Click an age band bar to filter the vehicle chart, and click a vehicle bar to filter the age chart.
    Shift-click for multi-select; double-click to reset.
    Use <em>Selection Level</em> to switch between Specific (single band) and General (age category grouping).
    Use <em>Traversal</em> to expand selection to all siblings or keep selected band only.
    Use the <strong>Min/Max Age sliders</strong> to filter the Road Class chart and accident map below.
  </div>
</div>
"""

with open("system_c.html", "r", encoding="utf-8") as _f:
    _html = _f.read()
_html = _html.replace("<body>", "<body>" + _STYLE, 1)
with open("system_c.html", "w", encoding="utf-8") as _f:
    _f.write(_html)

print("system_c.html saved - open in browser to interact.")
