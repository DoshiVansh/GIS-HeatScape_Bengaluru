"""Local Streamlit companion dashboard for HeatScape Bengaluru outputs."""

from __future__ import annotations

from pathlib import Path

import folium
import geopandas as gpd
import pandas as pd
import streamlit as st
from branca.colormap import LinearColormap
from streamlit_folium import st_folium

ROOT = Path(__file__).resolve().parents[1]
VECTORS = ROOT / "data/processed/vectors"
TABLES = ROOT / "results/tables"

st.set_page_config(page_title="HeatScape Bengaluru", layout="wide")
st.title("HeatScape Bengaluru")
st.caption("Historical surface heat, provisional land cover, and relative ward vulnerability")
st.warning("Land-cover maps use GHSL/index-rule proxies without independent accuracy validation. "
           "LST is satellite skin temperature, not air temperature; scenario values are model associations.")

@st.cache_data(show_spinner="Loading project outputs…")
def load_layers():
    wards = gpd.read_file(VECTORS / "wards_hvi.gpkg", layer="wards_hvi").to_crs(4326)
    grid = gpd.read_file(VECTORS / "grid_500m.gpkg", layer="grid").to_crs(4326)
    ranking = pd.read_csv(TABLES / "hvi_top10.csv")
    scenario_path = TABLES / "scenario_2035.csv"
    scenario = pd.read_csv(scenario_path) if scenario_path.exists() else pd.DataFrame()
    return wards, grid, ranking, scenario

try:
    wards, grid, ranking, scenario = load_layers()
except Exception as exc:
    st.error(f"Project outputs are not available yet: {exc}")
    st.stop()

left, right = st.columns([1, 2])
with left:
    layer = st.selectbox("Map layer", ["Ward HVI", "2025 heat hotspots"])
    ward_name = st.selectbox("Focus ward", ["All wards"] + wards.sort_values("ward_name")["ward_name"].tolist())
    st.subheader("Highest HVI wards")
    st.dataframe(ranking, use_container_width=True, hide_index=True)
    if not scenario.empty:
        st.subheader("2035 scenario summary")
        st.dataframe(scenario[["scenario", "built_km2", "tree_km2", "mean_dLST_c", "p5_dLST_c", "p95_dLST_c"]],
                     use_container_width=True, hide_index=True)
    else:
        st.info("Run scripts/52_scenario_2035.py to populate the scenario panel.")

if ward_name != "All wards":
    wards = wards.loc[wards["ward_name"] == ward_name]
    center = wards.geometry.union_all().centroid
else:
    center = wards.geometry.union_all().centroid
map_obj = folium.Map(location=[center.y, center.x], zoom_start=10, tiles="CartoDB positron")

if layer == "Ward HVI":
    colors = LinearColormap(["#ffffcc", "#fd8d3c", "#800026"], vmin=0, vmax=1)
    folium.GeoJson(
        wards,
        name="Ward HVI",
        tooltip=folium.GeoJsonTooltip(fields=["ward_name", "hvi", "rank"],
                                      aliases=["Ward", "Relative HVI", "Rank"]),
        style_function=lambda feature: {
            "fillColor": colors(float(feature["properties"].get("hvi", 0))),
            "color": "#555555", "weight": 0.5, "fillOpacity": 0.7,
        },
    ).add_to(map_obj)
    colors.caption = "Relative HVI (0–1)"
    colors.add_to(map_obj)
else:
    hot = grid.loc[grid["hot_class_2025"].isin(["hot95", "hot99"])].copy()
    folium.GeoJson(
        hot,
        name="2025 Gi* hot95+ cells",
        tooltip=folium.GeoJsonTooltip(fields=["cell_id", "ward_id", "lst_mean_2025", "pct_tree_2025"],
                                      aliases=["Cell", "Ward", "LST °C", "Tree fraction"]),
        style_function=lambda feature: {"fillColor": "#d73027", "color": "#8b0000",
                                        "weight": 0.5, "fillOpacity": 0.55},
    ).add_to(map_obj)
    st.caption(f"2025 cells classed hot95+: {len(hot)}")

folium.LayerControl().add_to(map_obj)
with right:
    st_folium(map_obj, use_container_width=True, height=680, returned_objects=[])
