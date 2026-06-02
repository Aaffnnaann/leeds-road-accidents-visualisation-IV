"""
System D: Integrated Risk Explorer

An improved multiview dashboard that combines the strongest ideas from the
existing systems into one coordinated risk-analysis workflow.

Views:
  1. Global summary KPIs
  2. Hour x day heatmap with click selection
  3. Accident location map linked to the selected time block
  4. Ranked risk bars by road surface and weather
  5. Age band / casualty class detail
  6. Vehicle type detail
"""

import pandas as pd
import altair as alt

alt.data_transformers.disable_max_rows()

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
casualty_class_map = {1: "Driver/Rider", 2: "Passenger", 3: "Pedestrian"}
sex_map = {1: "Male", 2: "Female"}
vehicle_map = {
    1: "Pedal Cycle",
    2: "Motorcycle <=50cc",
    3: "Motorcycle <=125cc",
    4: "Motorcycle <=500cc",
    5: "Motorcycle >500cc",
    8: "Taxi",
    9: "Car",
    10: "Minibus",
    11: "Bus/Coach",
    16: "Ridden Horse",
    19: "Van <=3.5t",
    20: "Goods 3.5-7.5t",
    21: "Goods >=7.5t",
    22: "Mobility Scooter",
    90: "Other Vehicle",
    97: "Motorcycle unknown",
}

df["Severity"] = df["Casualty Severity"].map(severity_map)
df["Road_Surface"] = df["Road Surface"].map(road_surface_map)
df["Lighting"] = df["Lighting Conditions"].map(lighting_map)
df["Weather"] = df["Weather Conditions"].map(weather_map)
df["Casualty_Class"] = df["Casualty Class"].map(casualty_class_map)
df["Sex"] = df["Sex of Casualty"].map(sex_map)
df["Vehicle_Type"] = df["Type of Vehicle"].map(vehicle_map).fillna("Other/Unknown")
df["Age"] = df["Age of Casualty"]
df["Hour"] = (df["Time (24hr)"] // 100).clip(0, 23)
df["Hour_Label"] = df["Hour"].map(lambda hour: f"{int(hour):02d}:00")
df["Date"] = pd.to_datetime(df["Accident Date"], dayfirst=True)
df["DayOfWeek"] = df["Date"].dt.day_name()
df["High_Risk"] = df["Severity"].isin(["Fatal", "Serious"]).astype(int)
df["Is_Pedestrian"] = (df["Casualty_Class"] == "Pedestrian").astype(int)

age_bins = [0, 15, 25, 45, 65, 100]
age_labels = ["0-15", "16-25", "26-45", "46-65", "66+"]
df["Age_Band"] = pd.cut(df["Age"], bins=age_bins, labels=age_labels, right=True)

day_order = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]
hour_order = [f"{hour:02d}:00" for hour in range(24)]
severity_order = ["Fatal", "Serious", "Slight"]
severity_colors = ["#b2182b", "#ef8a62", "#4daf4a"]

severity_filter = alt.param(
    name="severity_filter",
    bind=alt.binding_select(options=["All"] + severity_order, name="Severity: "),
    value="All",
)
surface_filter = alt.param(
    name="surface_filter",
    bind=alt.binding_select(
        options=["All", "Dry", "Wet/Damp", "Snow", "Frost/Ice", "Flood"],
        name="Road surface: ",
    ),
    value="All",
)
min_age = alt.param(
    name="min_age",
    bind=alt.binding_range(min=0, max=90, step=5, name="Min age: "),
    value=0,
)
max_age = alt.param(
    name="max_age",
    bind=alt.binding_range(min=10, max=100, step=5, name="Max age: "),
    value=100,
)

time_sel = alt.selection_point(
    name="time_sel",
    fields=["DayOfWeek", "Hour_Label"],
    empty="all",
    toggle="event.shiftKey",
    clear="dblclick",
)
vehicle_sel = alt.selection_point(
    name="vehicle_sel",
    fields=["Vehicle_Type"],
    empty="all",
    toggle="event.shiftKey",
    clear="dblclick",
)

global_filter = (
    "(severity_filter == 'All' || datum.Severity == severity_filter) && "
    "(surface_filter == 'All' || datum.Road_Surface == surface_filter) && "
    "datum.Age >= min_age && datum.Age <= max_age"
)

base = alt.Chart(df).transform_filter(global_filter)

title = alt.TitleParams(
    "System D: Integrated Risk Explorer",
    anchor="middle",
    subtitle=[
        "Use the global filters, click a time cell, then inspect linked location, environment, age, and vehicle patterns.",
        "Shift-click adds selections. Double-click clears a selected view.",
    ],
)

kpis = (
    alt.hconcat(
        base.transform_aggregate(value="count()")
        .transform_calculate(metric="'Casualties'")
        .mark_text(fontSize=24, fontWeight="bold", color="#263238")
        .encode(text=alt.Text("value:Q", format=","))
        .properties(width=170, height=54, title="Casualties"),
        base.transform_aggregate(value="sum(High_Risk)")
        .transform_calculate(metric="'Fatal + Serious'")
        .mark_text(fontSize=24, fontWeight="bold", color="#b2182b")
        .encode(text=alt.Text("value:Q", format=","))
        .properties(width=170, height=54, title="Fatal + Serious"),
        base.transform_aggregate(value="mean(Age)")
        .mark_text(fontSize=24, fontWeight="bold", color="#2f5d62")
        .encode(text=alt.Text("value:Q", format=".1f"))
        .properties(width=170, height=54, title="Average Age"),
        base.transform_aggregate(value="sum(Is_Pedestrian)")
        .mark_text(fontSize=24, fontWeight="bold", color="#6a3d9a")
        .encode(text=alt.Text("value:Q", format=","))
        .properties(width=170, height=54, title="Pedestrians"),
        spacing=12,
    )
    .resolve_scale(color="independent")
)

time_heatmap = (
    base.mark_rect()
    .encode(
        x=alt.X("Hour_Label:N", title="Hour", sort=hour_order, axis=alt.Axis(labelAngle=-45)),
        y=alt.Y("DayOfWeek:N", title="Day", sort=day_order),
        color=alt.Color("count():Q", scale=alt.Scale(scheme="viridis"), legend=alt.Legend(title="Casualties")),
        stroke=alt.condition(time_sel, alt.value("#111111"), alt.value("#ffffff")),
        strokeWidth=alt.condition(time_sel, alt.value(2.5), alt.value(0.5)),
        tooltip=[
            alt.Tooltip("DayOfWeek:N", title="Day"),
            alt.Tooltip("Hour_Label:N", title="Hour"),
            alt.Tooltip("count():Q", title="Casualties"),
        ],
    )
    .properties(width=610, height=250, title="When casualties happen")
    .add_params(time_sel)
)

location_map = (
    base.transform_filter(time_sel)
    .mark_circle(size=26)
    .encode(
        x=alt.X(
            "Grid Ref\\: Easting:Q",
            title="",
            scale=alt.Scale(zero=False),
            axis=alt.Axis(labels=False, ticks=False, grid=False, domain=False),
        ),
        y=alt.Y(
            "Grid Ref\\: Northing:Q",
            title="",
            scale=alt.Scale(zero=False),
            axis=alt.Axis(labels=False, ticks=False, grid=False, domain=False),
        ),
        color=alt.Color(
            "Severity:N",
            sort=severity_order,
            scale=alt.Scale(domain=severity_order, range=severity_colors),
            legend=alt.Legend(title="Severity"),
        ),
        opacity=alt.value(0.72),
        tooltip=[
            alt.Tooltip("Severity:N"),
            alt.Tooltip("Age:Q"),
            alt.Tooltip("Casualty_Class:N", title="Casualty class"),
            alt.Tooltip("Vehicle_Type:N", title="Vehicle"),
            alt.Tooltip("Weather:N"),
            alt.Tooltip("Road_Surface:N", title="Road surface"),
            alt.Tooltip("Lighting:N"),
        ],
    )
    .properties(width=330, height=250, title="Where selected casualties happened")
)

environment_bars = (
    base.transform_filter(time_sel)
    .transform_aggregate(
        casualties="count()",
        high_risk="sum(High_Risk)",
        groupby=["Road_Surface", "Weather"],
    )
    .transform_calculate(
        risk_rate="datum.high_risk / datum.casualties",
        condition="datum.Weather + ' / ' + datum.Road_Surface",
    )
    .transform_window(rank="rank()", sort=[alt.SortField("casualties", order="descending")])
    .transform_filter("datum.rank <= 12")
    .mark_bar(cornerRadiusEnd=3)
    .encode(
        y=alt.Y("condition:N", title="", sort="-x"),
        x=alt.X("casualties:Q", title="Casualties"),
        color=alt.Color(
            "risk_rate:Q",
            title="Fatal/serious share",
            scale=alt.Scale(scheme="yelloworangered", domain=[0, 0.25]),
        ),
        tooltip=[
            alt.Tooltip("condition:N", title="Condition"),
            alt.Tooltip("casualties:Q", title="Casualties"),
            alt.Tooltip("high_risk:Q", title="Fatal + serious"),
            alt.Tooltip("risk_rate:Q", title="Fatal/serious share", format=".1%"),
        ],
    )
    .properties(width=470, height=300, title="Highest-volume environment combinations")
)

age_detail = (
    base.transform_filter(time_sel)
    .transform_filter(vehicle_sel)
    .mark_bar()
    .encode(
        x=alt.X("Age_Band:N", title="Age band", sort=age_labels),
        y=alt.Y("count():Q", title="Casualties"),
        color=alt.Color(
            "Casualty_Class:N",
            scale=alt.Scale(
                domain=["Driver/Rider", "Passenger", "Pedestrian"],
                range=["#1b9e77", "#d95f02", "#7570b3"],
            ),
            legend=alt.Legend(title="Casualty class"),
        ),
        tooltip=[
            alt.Tooltip("Age_Band:N", title="Age band"),
            alt.Tooltip("Casualty_Class:N", title="Casualty class"),
            alt.Tooltip("count():Q", title="Casualties"),
        ],
    )
    .properties(width=470, height=300, title="Who is affected")
)

vehicle_detail = (
    base.transform_filter(time_sel)
    .transform_aggregate(casualties="count()", high_risk="sum(High_Risk)", groupby=["Vehicle_Type"])
    .transform_calculate(risk_rate="datum.high_risk / datum.casualties")
    .transform_window(rank="rank()", sort=[alt.SortField("casualties", order="descending")])
    .transform_filter("datum.rank <= 12")
    .mark_bar(cornerRadiusEnd=3)
    .encode(
        y=alt.Y("Vehicle_Type:N", title="", sort="-x"),
        x=alt.X("casualties:Q", title="Casualties"),
        color=alt.condition(vehicle_sel, alt.value("#2f5d62"), alt.value("#b8c7cc")),
        tooltip=[
            alt.Tooltip("Vehicle_Type:N", title="Vehicle"),
            alt.Tooltip("casualties:Q", title="Casualties"),
            alt.Tooltip("high_risk:Q", title="Fatal + serious"),
            alt.Tooltip("risk_rate:Q", title="Fatal/serious share", format=".1%"),
        ],
    )
    .properties(width=470, height=300, title="Vehicle types, ranked")
    .add_params(vehicle_sel)
)

dashboard = (
    (kpis & (time_heatmap | location_map) & (environment_bars | age_detail) & vehicle_detail)
    .add_params(severity_filter, surface_filter, min_age, max_age)
    .resolve_scale(color="independent")
    .configure_view(stroke=None)
    .configure_axis(labelFont="Arial", titleFont="Arial")
    .configure_title(font="Arial", subtitleFont="Arial")
    .properties(title=title)
)

dashboard.save("system_d.html")

style = """
<style>
  body {
    background: #f5f7f2;
    font-family: Arial, sans-serif;
    margin: 0;
    color: #263238;
  }
  #site-header {
    background: #ffffff;
    border-bottom: 3px solid #2f5d62;
    padding: 22px 40px 18px;
    box-shadow: 0 2px 10px rgba(0,0,0,0.08);
  }
  #site-header .back-btn {
    display: inline-block;
    margin-bottom: 12px;
    color: #2f5d62;
    text-decoration: none;
    font-size: 13px;
    font-weight: bold;
  }
  #site-header h1 {
    font-size: 28px;
    margin: 0 0 8px;
    letter-spacing: 1px;
    text-transform: uppercase;
  }
  .info-box {
    max-width: 980px;
    background: #eef5f1;
    border-left: 4px solid #2f5d62;
    border-radius: 8px;
    padding: 12px 16px;
    line-height: 1.55;
    font-size: 13px;
  }
  .vega-embed {
    padding: 24px 40px 36px !important;
  }
  form.vega-bindings {
    background: #ffffff;
    border: 1px solid #d8e0dc;
    border-radius: 8px;
    display: inline-flex;
    flex-wrap: wrap;
    gap: 14px;
    padding: 10px 12px;
    margin-bottom: 12px;
  }
  form.vega-bindings label {
    font-size: 13px;
    font-weight: bold;
    color: #263238;
  }
</style>
<div id="site-header">
  <a href="../index.html" class="back-btn">&#8592; Home</a>
  <h1>System D: Integrated Risk Explorer</h1>
  <div class="info-box">
    <strong>How to interact:</strong> Use the global filters first, click a time cell in the heatmap, then compare the linked map,
    environment ranking, age profile, and vehicle ranking. Shift-click to add selections and double-click to clear.
  </div>
</div>
"""

with open("system_d.html", "r", encoding="utf-8") as html_file:
    html = html_file.read()

html = html.replace("<body>", "<body>" + style, 1)

with open("system_d.html", "w", encoding="utf-8") as html_file:
    html_file.write(html)

print("system_d.html saved - open in browser to interact.")
