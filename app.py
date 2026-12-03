"""
Food Capacity Tracker - Streamlit prototype
Tracks national food production, processing plant capacity, and the gap between them.

ALL DATA BELOW IS ILLUSTRATIVE SAMPLE DATA. Replace with FAOSTAT / company / registry data.
Run:  streamlit run app.py
"""
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

st.set_page_config(page_title="Food Capacity Tracker", page_icon="🌾", layout="wide")

# ---------------------------------------------------------------------------
# SAMPLE DATA (replace with real sources)
# ---------------------------------------------------------------------------
# National figures per commodity, tonnes per year
NATIONAL = pd.DataFrame(
    [
        # commodity, production, demand, imports, post_harvest_loss_pct
        ("Rice", 5_200_000, 7_300_000, 2_100_000, 30),
        ("Maize", 11_500_000, 12_000_000, 300_000, 25),
        ("Cassava", 60_000_000, 58_000_000, 0, 35),
        ("Tomato", 3_600_000, 3_400_000, 100_000, 45),
        ("Palm oil", 1_100_000, 2_300_000, 700_000, 20),
    ],
    columns=["commodity", "production_t", "demand_t", "imports_t", "post_harvest_loss_pct"],
)

# Companies
COMPANIES = pd.DataFrame(
    [
        ("Company A Rice Mills", "Processor", "Private", "Self-reported"),
        ("Company B Agro", "Producer + Processor", "Private", "Verified"),
        ("Company C Foods", "Processor", "Private", "Verified"),
        ("Company D Cassava Co-op", "Processor", "Cooperative", "Estimated"),
        ("Company E Oil Palm Ltd", "Producer + Processor", "Private", "Verified"),
        ("Company F Tomato Processing", "Processor", "Private", "Self-reported"),
        ("Company G Maize Milling", "Processor", "Private", "Self-reported"),
        ("Company H Farms", "Producer", "Private", "Estimated"),
    ],
    columns=["company", "type", "ownership", "verification"],
)

# Plants: company, commodity, plant type, state, lat, lon, capacity t/yr, utilization %
PLANTS = pd.DataFrame(
    [
        ("Company A Rice Mills", "Rice", "Milling", "Kebbi", 12.45, 4.20, 400_000, 55),
        ("Company A Rice Mills", "Rice", "Milling", "Ebonyi", 6.30, 8.10, 250_000, 60),
        ("Company B Agro", "Rice", "Milling", "Kano", 12.00, 8.52, 300_000, 70),
        ("Company B Agro", "Maize", "Milling", "Kaduna", 10.52, 7.44, 600_000, 65),
        ("Company G Maize Milling", "Maize", "Milling", "Oyo", 7.85, 3.93, 500_000, 50),
        ("Company G Maize Milling", "Maize", "Cold storage", "Ogun", 6.90, 3.35, 200_000, 40),
        ("Company C Foods", "Cassava", "Starch/flour", "Benue", 7.73, 8.52, 900_000, 45),
        ("Company D Cassava Co-op", "Cassava", "Starch/flour", "Oyo", 8.15, 3.60, 700_000, 38),
        ("Company D Cassava Co-op", "Cassava", "Starch/flour", "Delta", 5.70, 5.90, 500_000, 42),
        ("Company F Tomato Processing", "Tomato", "Paste/canning", "Lagos", 6.52, 3.38, 250_000, 62),
        ("Company F Tomato Processing", "Tomato", "Paste/canning", "Kano", 11.98, 8.55, 150_000, 48),
        ("Company E Oil Palm Ltd", "Palm oil", "Oil extraction", "Edo", 6.34, 5.63, 500_000, 72),
        ("Company E Oil Palm Ltd", "Palm oil", "Oil extraction", "Cross River", 5.00, 8.32, 350_000, 66),
        ("Company H Farms", "Maize", "Cold storage", "Kwara", 8.50, 4.55, 150_000, 35),
    ],
    columns=["company", "commodity", "plant_type", "state", "lat", "lon", "capacity_t", "utilization_pct"],
).merge(COMPANIES[["company", "verification"]], on="company")

# ---------------------------------------------------------------------------
# CALCULATIONS
# ---------------------------------------------------------------------------
def build_summary() -> pd.DataFrame:
    cap = PLANTS.groupby("commodity", as_index=False).agg(
        installed_capacity_t=("capacity_t", "sum"),
        plants=("company", "count"),
    )
    PLANTS_ = PLANTS.assign(used_t=PLANTS.capacity_t * PLANTS.utilization_pct / 100)
    used = PLANTS_.groupby("commodity", as_index=False).agg(used_t=("used_t", "sum"))
    df = NATIONAL.merge(cap, on="commodity", how="left").merge(used, on="commodity", how="left")
    df[["installed_capacity_t", "plants", "used_t"]] = df[["installed_capacity_t", "plants", "used_t"]].fillna(0)
    df["utilization_pct"] = (df.used_t / df.installed_capacity_t * 100).round(0)
    df["self_sufficiency_pct"] = (df.production_t / df.demand_t * 100).round(0)
    df["import_dependency_pct"] = (df.imports_t / df.demand_t * 100).round(0)
    df["processing_coverage_pct"] = (df.installed_capacity_t / df.production_t * 100).clip(upper=100).round(0)
    df["unprocessed_t"] = (df.production_t - df.installed_capacity_t).clip(lower=0)
    df["supply_gap_t"] = (df.demand_t - df.production_t).clip(lower=0)
    # Sustainability score (0-100): weights are an assumption, adjust in sidebar
    return df


def score(df: pd.DataFrame, w_self, w_proc, w_loss, w_imp) -> pd.Series:
    total = w_self + w_proc + w_loss + w_imp or 1
    s = (
        w_self * df.self_sufficiency_pct.clip(upper=100)
        + w_proc * df.processing_coverage_pct
        + w_loss * (100 - df.post_harvest_loss_pct)
        + w_imp * (100 - df.import_dependency_pct)
    ) / total
    return s.round(0)


summary = build_summary()

# ---------------------------------------------------------------------------
# SIDEBAR
# ---------------------------------------------------------------------------
st.sidebar.title("🌾 Food Capacity Tracker")
st.sidebar.caption("Prototype · Nigeria · sample data")
page = st.sidebar.radio("View", ["Dashboard", "Plant map", "Capacity gap", "Companies", "Submit a plant"])

st.sidebar.markdown("---")
st.sidebar.markdown("**Sustainability score weights**")
w1 = st.sidebar.slider("Self-sufficiency", 0, 10, 4)
w2 = st.sidebar.slider("Processing coverage", 0, 10, 3)
w3 = st.sidebar.slider("Low post-harvest loss", 0, 10, 2)
w4 = st.sidebar.slider("Low import dependency", 0, 10, 1)
summary["score"] = score(summary, w1, w2, w3, w4)

selected = st.sidebar.multiselect(
    "Commodities", list(summary.commodity), default=list(summary.commodity)
)
view = summary[summary.commodity.isin(selected)]
plants_view = PLANTS[PLANTS.commodity.isin(selected)]

st.warning("⚠️ All figures are **illustrative sample data**, not real statistics. Replace before any real use.")

# ---------------------------------------------------------------------------
# PAGES
# ---------------------------------------------------------------------------
if page == "Dashboard":
    st.title("Nigeria · Food Capacity Dashboard")
    if view.empty:
        st.info("Select at least one commodity.")
        st.stop()

    overall = int(view.score.mean())
    c1, c2, c3, c4 = st.columns(4)
    c1.metric("Sustainability score", f"{overall}/100")
    c2.metric("Processing plants", int(view.plants.sum()))
    c3.metric("Installed capacity", f"{view.installed_capacity_t.sum()/1e6:.1f} Mt/yr")
    c4.metric("Avg. utilization", f"{view.utilization_pct.mean():.0f}%")

    left, right = st.columns(2)
    with left:
        fig = px.bar(
            view, x="commodity", y="score", color="score",
            color_continuous_scale="RdYlGn", range_color=[0, 100],
            title="Sustainability score by commodity",
        )
        st.plotly_chart(fig, width="stretch")
    with right:
        long = view.melt(
            id_vars="commodity",
            value_vars=["self_sufficiency_pct", "processing_coverage_pct", "post_harvest_loss_pct", "import_dependency_pct"],
            var_name="indicator", value_name="percent",
        )
        long["indicator"] = long.indicator.str.replace("_pct", "").str.replace("_", " ").str.title()
        fig = px.bar(long, x="commodity", y="percent", color="indicator", barmode="group",
                     title="Key indicators (%)")
        st.plotly_chart(fig, width="stretch")

    st.subheader("Summary table")
    show = view[["commodity", "production_t", "demand_t", "installed_capacity_t", "utilization_pct",
                 "self_sufficiency_pct", "processing_coverage_pct", "post_harvest_loss_pct", "score"]]
    st.dataframe(show, width="stretch", hide_index=True)

elif page == "Plant map":
    st.title("Processing plant map")
    if plants_view.empty:
        st.info("No plants for the selected commodities.")
        st.stop()
    fig = px.scatter_map(
        plants_view, lat="lat", lon="lon", size="capacity_t", color="commodity",
        hover_name="company",
        hover_data={"plant_type": True, "state": True, "capacity_t": ":,", "utilization_pct": True,
                    "verification": True, "lat": False, "lon": False},
        zoom=5, center={"lat": 9.1, "lon": 8.7}, height=620, size_max=35,
    )
    fig.update_layout(map_style="open-street-map", margin=dict(l=0, r=0, t=0, b=0))
    st.plotly_chart(fig, width="stretch")
    st.caption("Bubble size = installed capacity (t/yr).")
    st.dataframe(plants_view, width="stretch", hide_index=True)

elif page == "Capacity gap":
    st.title("Capacity gap analysis")
    st.markdown(
        "**Production − processing capacity** shows what can't be processed domestically. "
        "**Demand − production** shows what can't be supplied domestically."
    )
    if view.empty:
        st.info("Select at least one commodity.")
        st.stop()

    fig = go.Figure()
    fig.add_bar(name="Production", x=view.commodity, y=view.production_t)
    fig.add_bar(name="Processing capacity", x=view.commodity, y=view.installed_capacity_t)
    fig.add_bar(name="Demand", x=view.commodity, y=view.demand_t)
    fig.update_layout(barmode="group", yaxis_title="tonnes / year", yaxis_type="log",
                      title="Supply vs processing vs demand (log scale)")
    st.plotly_chart(fig, width="stretch")

    gap = view[["commodity", "unprocessed_t", "supply_gap_t"]].rename(
        columns={"unprocessed_t": "Unprocessed production (t)", "supply_gap_t": "Supply shortfall (t)"}
    )
    st.dataframe(gap, width="stretch", hide_index=True)

    for _, r in view.iterrows():
        msgs = []
        if r.unprocessed_t > 0:
            msgs.append(f"{r.unprocessed_t/1e6:.1f} Mt of production exceeds processing capacity")
        if r.supply_gap_t > 0:
            msgs.append(f"{r.supply_gap_t/1e6:.1f} Mt short of demand (self-sufficiency {r.self_sufficiency_pct:.0f}%)")
        if msgs:
            st.write(f"**{r.commodity}:** " + "; ".join(msgs) + ".")

elif page == "Companies":
    st.title("Companies")
    comp = PLANTS.groupby("company", as_index=False).agg(
        plants=("capacity_t", "count"), capacity_t=("capacity_t", "sum"),
        commodities=("commodity", lambda s: ", ".join(sorted(set(s)))),
    ).merge(COMPANIES, on="company")
    st.dataframe(comp, width="stretch", hide_index=True)
    fig = px.bar(comp.sort_values("capacity_t"), x="capacity_t", y="company", color="verification",
                 orientation="h", title="Installed capacity by company (t/yr)")
    st.plotly_chart(fig, width="stretch")
    st.caption("Verification: Verified = checked by admin · Self-reported = company submitted · Estimated = modeled.")

elif page == "Submit a plant":
    st.title("Submit a plant (demo)")
    st.caption("In the full website this would require a company login and admin approval.")
    with st.form("submit"):
        company = st.text_input("Company name")
        commodity = st.selectbox("Commodity", list(NATIONAL.commodity))
        ptype = st.selectbox("Plant type", ["Milling", "Cold storage", "Starch/flour", "Paste/canning", "Oil extraction", "Dairy", "Other"])
        state = st.text_input("State / region")
        c1, c2 = st.columns(2)
        lat = c1.number_input("Latitude", value=9.0, format="%.4f")
        lon = c2.number_input("Longitude", value=8.0, format="%.4f")
        cap = st.number_input("Installed capacity (t/yr)", min_value=0, step=10_000)
        util = st.slider("Utilization (%)", 0, 100, 50)
        ok = st.form_submit_button("Submit for review")
    if ok:
        st.success(f"Received: {company or 'Unnamed company'} · {commodity} · {cap:,} t/yr. "
                   "Status: **Self-reported, pending verification** (not saved in this demo).")
