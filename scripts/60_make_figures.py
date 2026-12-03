"""Build Phase 6 figures, README results, claim register, and report from outputs."""

from __future__ import annotations

import argparse
import json
import os
import subprocess
from pathlib import Path

os.environ.setdefault("MPLCONFIGDIR", "/tmp/heatscape-matplotlib")

import geopandas as gpd
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from matplotlib.colors import ListedColormap

from heatscape.config import ROOT, load_config

TABLES = ROOT / "results/tables"
VECTORS = ROOT / "data/processed/vectors"
FIGURES = ROOT / "reports/figures"
YEARS = [1995, 2005, 2015, 2025]
CLASS_NAMES = ["Built", "Tree", "Crop / grass", "Water", "Barren"]
CLASS_COLORS = ["#d73027", "#1a9850", "#fee08b", "#4575b4", "#bdbdbd"]
LST_COLORS = ["#313695", "#74add1", "#ffffbf", "#f46d43", "#a50026"]
PALETTE = ListedColormap(CLASS_COLORS)


def _save(fig: plt.Figure, name: str) -> None:
    fig.savefig(FIGURES / name, dpi=300, bbox_inches="tight", facecolor="white")
    plt.close(fig)


def _style(ax: plt.Axes, title: str, note: str = "") -> None:
    ax.set_title(title, loc="left", fontsize=12, fontweight="bold", pad=10)
    ax.set_axis_off()
    if note:
        ax.text(0.01, -0.04, note, transform=ax.transAxes, fontsize=7, color="#555555", va="top")


def _north_scale(ax: plt.Axes, length_m: float = 5000) -> None:
    """Add a north arrow and 5 km scale bar to projected map axes."""
    xmin, xmax = ax.get_xlim()
    ymin, ymax = ax.get_ylim()
    x = xmin + 0.08 * (xmax - xmin)
    y = ymin + 0.12 * (ymax - ymin)
    ax.plot([x, x + length_m], [y, y], color="#222222", lw=2, solid_capstyle="butt")
    ax.plot([x, x], [y - 500, y + 500], color="#222222", lw=1)
    ax.plot([x + length_m, x + length_m], [y - 500, y + 500], color="#222222", lw=1)
    ax.text(x + length_m / 2, y + 900, f"{length_m / 1000:g} km", ha="center", fontsize=7)
    nx = xmax - 0.09 * (xmax - xmin)
    ny = ymax - 0.12 * (ymax - ymin)
    ax.annotate("N", xy=(nx, ny), xytext=(nx, ny - 3000), ha="center", fontsize=9,
                arrowprops={"arrowstyle": "-|>", "lw": 1.1, "color": "#222222"})


def _map_frame(ax: plt.Axes, gdf: gpd.GeoDataFrame, title: str, note: str = "") -> None:
    gdf.boundary.plot(ax=ax, color="#353535", linewidth=0.23)
    _style(ax, title, note)
    _north_scale(ax)


def _pipeline() -> None:
    fig, ax = plt.subplots(figsize=(13, 4.4))
    ax.set_xlim(0, 13)
    ax.set_ylim(0, 4.3)
    ax.axis("off")
    boxes = [
        (0.25, "Open data", "Landsat · GHSL\nOSM · wards · DEM"),
        (2.8, "Earth Engine", "Seasonal composites\nindices · LST exports"),
        (5.35, "Python / GIS", "Proxy LULC change\n500 m features · stats"),
        (7.9, "PostGIS / models", "Spatial SQL · RF + SHAP\nHVI · scenarios"),
        (10.45, "Decision support", "Public GEE App\nreport · release"),
    ]
    for x, heading, detail in boxes:
        ax.add_patch(plt.Rectangle((x, 1.25), 2.15, 1.8, facecolor="#f1f5f9",
                                   edgecolor="#365f91", linewidth=1.5, zorder=2))
        ax.text(x + 1.075, 2.55, heading, ha="center", fontsize=11, weight="bold")
        ax.text(x + 1.075, 1.95, detail, ha="center", va="center", fontsize=9, linespacing=1.5)
    for x in [2.45, 5.0, 7.55, 10.1]:
        ax.annotate("", xy=(x + 0.30, 2.15), xytext=(x, 2.15),
                    arrowprops={"arrowstyle": "->", "lw": 1.6, "color": "#365f91"})
    ax.text(0.25, 0.55,
            "Four dry-season epochs (1995, 2005, 2015, 2025) · 30 m Earth Engine inputs summarized to a 500 m analysis grid",
            fontsize=9, color="#333333")
    ax.text(0.25, 0.18,
            "LULC maps are GHSL / spectral-rule proxies; no manual reference labels or independent accuracy assessment.",
            fontsize=8, color="#8c2d04")
    _save(fig, "fig01_pipeline.png")


def _study_area(wards: gpd.GeoDataFrame) -> None:
    core = wards.dissolve()
    analysis_path = VECTORS / "aoi_analysis_utm.gpkg"
    fig, ax = plt.subplots(figsize=(7.5, 7.2))
    if analysis_path.exists():
        analysis = gpd.read_file(analysis_path).to_crs(wards.crs)
        analysis.boundary.plot(ax=ax, color="#78909c", linewidth=0.7, linestyle="--", label="8 km analysis extent")
    else:
        buffered = gpd.GeoDataFrame(geometry=core.geometry.buffer(8000), crs=wards.crs)
        buffered.boundary.plot(ax=ax, color="#78909c", linewidth=0.7, linestyle="--", label="8 km analysis extent")
    core.plot(ax=ax, facecolor="#d9e8f5", edgecolor="#253746", linewidth=0.25)
    water_path = VECTORS / "osm_water.gpkg"
    if water_path.exists():
        water = gpd.read_file(water_path).to_crs(wards.crs)
        water.plot(ax=ax, color="#4575b4", linewidth=0.5, alpha=0.85)
    _style(ax, "Study area | Greater Bengaluru Authority wards",
           "369 wards · fixed 2025 boundary vintage applied to all epochs · OSM water shown where available")
    _north_scale(ax)
    _save(fig, "fig02_study_area.png")


def _lulc_maps(grid: gpd.GeoDataFrame) -> None:
    fig, axes = plt.subplots(2, 2, figsize=(10, 10))
    for ax, year in zip(axes.flat, YEARS):
        cols = [f"pct_{c}_{year}" for c in ["built", "tree", "vegetation", "water", "barren"]]
        # Phase 4 names the third fallback class "vegetation"; it represents
        # the project's crop/grass/shrub class, while "tree" is separate.
        fractions = grid[cols].copy()
        majority = fractions.to_numpy().argmax(axis=1)
        layer = grid.copy()
        layer["class_code"] = majority
        layer.plot(ax=ax, column="class_code", cmap=PALETTE, vmin=0, vmax=4,
                   linewidth=0, legend=False)
        _style(ax, str(year), "Majority class by 500 m cell · provisional proxy map")
        _north_scale(ax)
    handles = [plt.Line2D([0], [0], marker="s", color="w", markerfacecolor=c, markersize=9, label=n)
               for c, n in zip(CLASS_COLORS, CLASS_NAMES)]
    fig.legend(handles=handles, ncol=5, loc="lower center", bbox_to_anchor=(0.5, 0.015), frameon=False)
    fig.suptitle("Land-cover proxy maps | 1995–2025", fontsize=15, fontweight="bold", y=0.99)
    fig.text(0.5, 0.045, "500 m cell summaries from GHSL built-surface threshold and NDVI/MNDWI rules; no independent validation.",
             ha="center", fontsize=8, color="#8c2d04")
    _save(fig, "fig03_lulc_four_epochs.png")


def _area_chart() -> None:
    data = pd.read_csv(TABLES / "area_by_class.csv")
    names = {1: "Built", 2: "Tree", 3: "Crop / grass", 4: "Water", 5: "Barren"}
    pivot = data.pivot(index="year", columns="class", values="area_km2").sort_index()
    fig, ax = plt.subplots(figsize=(9, 5.2))
    bottom = np.zeros(len(pivot))
    for class_id, color, label in zip(range(1, 6), CLASS_COLORS, CLASS_NAMES):
        vals = pivot[class_id].to_numpy()
        ax.bar(pivot.index.astype(str), vals, bottom=bottom, color=color, label=label, width=0.66)
        bottom += vals
    ax.set_ylabel("Area (km²)")
    ax.set_title("Mapped class area by epoch", loc="left", weight="bold")
    ax.legend(ncol=3, frameon=False, loc="upper center", bbox_to_anchor=(0.5, -0.12))
    ax.grid(axis="y", alpha=0.2)
    fig.text(0.01, 0.005, "Class areas are provisional; categories are GHSL / spectral-rule outputs, not validated land-cover estimates.", fontsize=8)
    _save(fig, "fig04_area_by_class.png")


def _transition_heatmap() -> None:
    data = pd.read_csv(TABLES / "transition_1995_2025.csv")
    names = {1: "Built", 2: "Tree", 3: "Crop / grass", 4: "Water", 5: "Barren"}
    mat = data.pivot(index="from_class", columns="to_class", values="area_km2").reindex(index=range(1, 6), columns=range(1, 6))
    fig, ax = plt.subplots(figsize=(7.2, 6.2))
    image = ax.imshow(mat.fillna(0).values, cmap="YlOrRd")
    ax.set_xticks(range(5), [names[i] for i in range(1, 6)], rotation=30, ha="right")
    ax.set_yticks(range(5), [names[i] for i in range(1, 6)])
    ax.set_xlabel("2025 proxy class")
    ax.set_ylabel("1995 proxy class")
    ax.set_title("1995 → 2025 class transitions", loc="left", weight="bold")
    for i in range(5):
        for j in range(5):
            val = mat.iloc[i, j]
            if pd.notna(val):
                ax.text(j, i, f"{val:.1f}", ha="center", va="center", fontsize=8,
                        color="white" if val > mat.to_numpy().max() * 0.55 else "#222222")
    fig.colorbar(image, ax=ax, label="Area (km²)", shrink=0.8)
    fig.text(0.01, 0.005, "From/to labels are provisional GHSL / spectral-rule classes; interpret transitions cautiously.", fontsize=8)
    _save(fig, "fig05_transition_heatmap_1995_2025.png")


def _lst_maps(grid: gpd.GeoDataFrame) -> None:
    fig, axes = plt.subplots(2, 2, figsize=(10, 10))
    norm = plt.Normalize(22, 48)
    for ax, year in zip(axes.flat, YEARS):
        grid.plot(ax=ax, column=f"lst_mean_{year}", cmap=ListedColormap(LST_COLORS),
                  vmin=22, vmax=48, linewidth=0)
        _style(ax, str(year), "Landsat surface skin temperature · 500 m cell mean")
        _north_scale(ax)
    mappable = plt.cm.ScalarMappable(norm=norm, cmap=ListedColormap(LST_COLORS))
    fig.colorbar(mappable, ax=axes.ravel().tolist(), orientation="horizontal", fraction=0.035, pad=0.04,
                 label="LST (°C)")
    fig.suptitle("Land-surface temperature | four epochs", fontsize=15, fontweight="bold", y=0.99)
    fig.text(0.5, 0.015, "Three-year January–April composites; cross-epoch differences also reflect sensor and acquisition conditions.",
             ha="center", fontsize=8)
    _save(fig, "fig06_lst_four_epochs.png")


def _lst_class() -> None:
    data = pd.read_csv(TABLES / "lst_by_class.csv")
    fig, ax = plt.subplots(figsize=(9, 5.4))
    for class_id, (name, color) in enumerate(zip(CLASS_NAMES, CLASS_COLORS), start=1):
        subset = data.loc[data["class"] == class_id].sort_values("year")
        ax.plot(subset.year, subset.mean_lst_c, marker="o", color=color, linewidth=2, label=name)
    ax.set_xticks(YEARS)
    ax.set_ylabel("Mean LST (°C)")
    ax.set_title("Mean surface temperature by proxy land-cover class", loc="left", weight="bold")
    ax.grid(alpha=0.22)
    ax.legend(ncol=3, frameon=False)
    fig.text(0.01, 0.005, "LULC classes are unvalidated proxies; class-conditional values are exploratory.", fontsize=8)
    _save(fig, "fig07_lst_by_class.png")


def _correlation_scatter() -> None:
    fig, axes = plt.subplots(2, 2, figsize=(9.5, 8))
    for ax, year in zip(axes.flat, YEARS):
        data = pd.read_csv(TABLES / f"corr_sample_{year}.csv")
        ax.scatter(data["ndvi"], data["lst"], s=5, alpha=0.16, color="#2b7bba", rasterized=True)
        slope, intercept = np.polyfit(data["ndvi"], data["lst"], 1)
        xs = np.linspace(data["ndvi"].quantile(0.01), data["ndvi"].quantile(0.99), 100)
        ax.plot(xs, slope * xs + intercept, color="#c43c39", linewidth=1.8)
        row = pd.read_csv(TABLES / "correlations.csv").query("year == @year and pair == 'lst_ndvi'").iloc[0]
        ax.set_title(f"{year} · Pearson r = {row['pearson_r']:.2f}", loc="left", weight="bold")
        ax.set_xlabel("NDVI")
        ax.set_ylabel("LST (°C)")
        ax.grid(alpha=0.18)
    fig.suptitle("LST and vegetation index association", fontsize=14, fontweight="bold")
    fig.text(0.01, 0.005, "Seeded 5,000-point samples per epoch; bivariate association only, not causal evidence.", fontsize=8)
    _save(fig, "fig08_lst_ndvi_scatter.png")


def _hotspot_maps(grid: gpd.GeoDataFrame, wards: gpd.GeoDataFrame) -> None:
    hot_colors = {"hot99": "#b2182b", "hot95": "#ef8a62", "hot90": "#fddbc7",
                  "not_sig": "#d9d9d9", "cold90": "#92c5de", "cold95": "#4393c3", "cold99": "#2166ac"}
    fig, axes = plt.subplots(2, 2, figsize=(10, 10))
    for ax, year in zip(axes.flat, YEARS):
        column = f"hot_class_{year}"
        grid.plot(ax=ax, color=grid[column].map(hot_colors).fillna("#d9d9d9"), linewidth=0)
        wards.boundary.plot(ax=ax, color="#333333", linewidth=0.18)
        _style(ax, str(year), "Getis–Ord Gi* categories · 500 m grid")
        _north_scale(ax)
    handles = [plt.Line2D([0], [0], marker="s", color="w", markerfacecolor=c, markersize=8, label=k)
               for k, c in hot_colors.items()]
    fig.legend(handles=handles, ncol=4, loc="lower center", bbox_to_anchor=(0.5, 0.015), frameon=False)
    fig.suptitle("Local surface-temperature clustering", fontsize=14, fontweight="bold", y=0.99)
    fig.text(0.5, 0.045, "Gi* uses row-standardized queen weights and the documented default self-weight; local tests are exploratory.",
             ha="center", fontsize=8)
    _save(fig, "fig09_gi_hotspots_4epochs.png")


def _chronic_map(chronic: gpd.GeoDataFrame, wards: gpd.GeoDataFrame) -> None:
    fig, ax = plt.subplots(figsize=(7.5, 7.2))
    wards.boundary.plot(ax=ax, color="#53636f", linewidth=0.22)
    if len(chronic):
        chronic.plot(ax=ax, color="#b2182b", linewidth=0)
        subtitle = f"{len(chronic)} cells met hot95+ in all four epochs"
    else:
        subtitle = "No cells met the strict hot95+ in all-four-epochs rule"
        ax.text(0.5, 0.5, "No chronic hotspot cells\nunder the four-epoch rule", transform=ax.transAxes,
                ha="center", va="center", fontsize=14, color="#7f1d1d",
                bbox={"boxstyle": "round,pad=0.6", "facecolor": "white", "edgecolor": "#999999", "alpha": 0.9})
    _style(ax, "Chronic hotspot screening", subtitle)
    _north_scale(ax)
    _save(fig, "fig10_chronic_hotspots.png")


def _shap_figures(grid: gpd.GeoDataFrame) -> None:
    importance = pd.read_csv(TABLES / "shap_importance.csv").sort_values("mean_abs_shap")
    fig, ax = plt.subplots(figsize=(8.5, 5.4))
    ax.barh(importance.feature, importance.mean_abs_shap, color="#365f91")
    ax.set_xlabel("Mean absolute SHAP value (°C contribution scale)")
    ax.set_title("Random Forest feature attribution", loc="left", weight="bold")
    ax.grid(axis="x", alpha=0.2)
    fig.text(0.01, 0.005, "2025 spatial-CV model; SHAP ranks are descriptive, not causal. LULC predictors are provisional.", fontsize=8)
    _save(fig, "fig11_shap_importance.png")

    # Reconstruct the configured deterministic model only if the local ignored model is absent.
    import joblib
    import shap
    from sklearn.ensemble import RandomForestRegressor

    predictors = ["ndvi_mean", "ndbi_mean", "mndwi_mean", "pct_built", "pct_tree", "pct_water",
                  "elev_mean", "slope_mean", "road_density", "dist_water_m", "dist_park_m", "pop_density"]
    annual = pd.read_csv(TABLES / "grid_features_long.csv").query("year == 2025").copy()
    annual = annual.dropna(subset=["lst_mean", *predictors])
    annual = annual.loc[annual.pct_water <= 0.5]
    model_path = ROOT / "results/models/rf_lst_driver.joblib"
    if model_path.exists():
        model = joblib.load(model_path)
    else:
        model = RandomForestRegressor(n_estimators=300, random_state=42, n_jobs=2, min_samples_leaf=2)
        model.fit(annual[predictors], annual.lst_mean)
    sample = annual.sample(n=min(1000, len(annual)), random_state=42)
    shap_values = np.asarray(shap.TreeExplainer(model)(sample[predictors]).values)
    selected = [name for name in ["ndvi_mean", "pct_built", "dist_water_m"] if name in predictors]
    fig, axes = plt.subplots(1, len(selected), figsize=(12, 3.8))
    for ax, name in zip(axes, selected):
        col = predictors.index(name)
        sc = ax.scatter(sample[name], shap_values[:, col], c=sample[name], s=8, alpha=0.45,
                        cmap="viridis", rasterized=True)
        ax.axhline(0, color="#555555", lw=0.7)
        ax.set_xlabel(name.replace("_", " "))
        ax.set_ylabel("SHAP value (°C)")
        ax.grid(alpha=0.15)
    fig.suptitle("Selected SHAP dependence views | 2025", fontsize=13, fontweight="bold")
    fig.text(0.01, 0.005, "Model attribution describes fitted predictions; correlated predictors and proxy LULC limit interpretation.", fontsize=8)
    _save(fig, "fig11b_shap_dependence.png")


def _hvi_map(wards_hvi: gpd.GeoDataFrame) -> None:
    fig = plt.figure(figsize=(11, 7.5))
    ax = fig.add_axes([0.04, 0.08, 0.64, 0.84])
    wards_hvi.plot(ax=ax, column="hvi", cmap="YlOrRd", vmin=0, vmax=1,
                   edgecolor="#565656", linewidth=0.22, legend=False)
    top = wards_hvi.nsmallest(10, "rank")
    points = top.representative_point()
    points.plot(ax=ax, color="white", edgecolor="#111111", markersize=32, zorder=5)
    label_offsets = [(4, 8), (7, 9), (10, 7), (0, 11), (-8, 8), (9, -9),
                     (-9, 8), (-10, -8), (8, 10), (-12, 9)]
    for _, row in top.iterrows():
        point = row.geometry.representative_point()
        offset = label_offsets[int(row["rank"]) - 1]
        ax.annotate(str(int(row["rank"])), (point.x, point.y), xytext=offset,
                    textcoords="offset points", ha="center", va="center", fontsize=6,
                    weight="bold", zorder=6,
                    bbox={"boxstyle": "circle,pad=0.2", "facecolor": "white", "edgecolor": "#111111", "lw": 0.6},
                    arrowprops={"arrowstyle": "-", "color": "#222222", "lw": 0.45})
    _style(ax, "", "Relative screening index; not validated against health outcomes")
    _north_scale(ax)
    fig.text(0.04, 0.95, "Ward Heat Vulnerability Index", fontsize=15, weight="bold")
    sm = plt.cm.ScalarMappable(norm=plt.Normalize(0, 1), cmap="YlOrRd")
    cax = fig.add_axes([0.68, 0.2, 0.025, 0.55])
    fig.colorbar(sm, cax=cax)
    fig.text(0.675, 0.77, "HVI", fontsize=8, ha="center")
    fig.text(0.75, 0.84, "Highest-ranked wards", fontsize=12, weight="bold")
    names = "\n".join(f"{int(row.rank):>2}. {row.ward_name}  ({row.hvi:.2f})" for row in top.itertuples())
    fig.text(0.75, 0.78, names, fontsize=8.4, va="top", linespacing=1.6)
    _save(fig, "fig12_hvi_map_top10.png")


def _scenario() -> None:
    data = pd.read_csv(TABLES / "ml_scenario_2035.csv")
    labels = {"bau": "BAU", "g05": "Green 5%", "g10": "Green 10%", "g20": "Green 20%"}
    data["label"] = data.scenario.map(labels)
    fig, axes = plt.subplots(1, 2, figsize=(12, 5.4))
    fig.subplots_adjust(wspace=0.42, bottom=0.24, top=0.84)
    colors = ["#4c78a8", "#72b7b2", "#54a24b", "#b5cf6b"]
    axes[0].bar(data.label, data.built_km2, color=colors)
    axes[0].set_ylabel("Built fraction area (km²)")
    axes[0].set_title("2035 built area under each scenario", loc="left", weight="bold")
    bars = axes[1].bar(data.label, data.delta_vs_2025_c, color=colors)
    axes[1].axhline(0, color="#555555", lw=0.8, linestyle="--")
    axes[1].set_ylim(-0.03, 0.005)
    axes[1].set_ylabel("Modelled mean change from 2025 (°C)", labelpad=9)
    axes[1].set_title("Estimated scenario change", loc="left", weight="bold")
    for bar, value in zip(bars, data.delta_vs_2025_c):
        axes[1].text(bar.get_x() + bar.get_width() / 2, value - 0.0012,
                     f"{value:+.3f}", ha="center", va="top", fontsize=8)
    for ax in axes:
        ax.tick_params(axis="x", rotation=18, labelsize=9)
        ax.grid(axis="y", alpha=0.2)
    fig.suptitle("Illustrative 2035 scenarios | 500 m cells", fontsize=13, fontweight="bold")
    fig.text(0.02, 0.025,
             "Historical LULC transitions allocate new built cells; the 2025 spatial-CV RF estimates LST response.\n"
             "Green targets convert 5/10/20% of built cover in hot, low-tree candidate cells. Changes are far below 0.72 °C RMSE; illustrative, not a forecast.",
             fontsize=8, ha="left", va="bottom")
    _save(fig, "fig13_scenario_2035.png")


def _db_timing() -> None:
    data = pd.read_csv(TABLES / "db_timing.csv")
    pivot = data.pivot(index="query_id", columns="indexed", values="median_ms")
    fig, ax = plt.subplots(figsize=(8, 4.5))
    x = np.arange(len(pivot))
    width = 0.36
    ax.bar(x - width / 2, pivot[False], width, label="No GiST", color="#9e9e9e")
    ax.bar(x + width / 2, pivot[True], width, label="GiST", color="#365f91")
    ax.set_xticks(x, pivot.index)
    ax.set_ylabel("Median query time (ms)")
    ax.set_title("PostGIS query timing on this project dataset", loc="left", weight="bold")
    ax.legend(frameon=False)
    ax.grid(axis="y", alpha=0.2)
    fig.text(0.01, 0.005, "Five runs, first discarded; small dataset and laptop timings do not support a general speedup claim.", fontsize=8)
    _save(fig, "fig14_db_timing.png")


def _accuracy_card() -> None:
    fig, ax = plt.subplots(figsize=(8.5, 4.8))
    ax.axis("off")
    ax.text(0.03, 0.83, "Independent LULC accuracy assessment", fontsize=17, weight="bold")
    ax.text(0.03, 0.58, "NOT COMPUTED", fontsize=26, weight="bold", color="#9b2226")
    ax.text(0.03, 0.38,
            "Historical manual reference labels and independent 2025 validation labels were skipped\n"
            "at the project owner's request because of the submission deadline.", fontsize=11, linespacing=1.6)
    ax.text(0.03, 0.14,
            "The four LULC layers use GHSL built-surface thresholds plus NDVI/MNDWI rules.\n"
            "No overall accuracy, Kappa, precision, recall, or F1 score is claimed.",
            fontsize=10, color="#444444", linespacing=1.5)
    _save(fig, "fig15_accuracy_table.png")


def make_figures() -> None:
    FIGURES.mkdir(parents=True, exist_ok=True)
    grid = gpd.read_file(VECTORS / "grid_500m.gpkg", layer="grid")
    wards = gpd.read_file(VECTORS / "wards_utm.gpkg", layer="wards")
    chronic_path = VECTORS / "chronic_hotspots.gpkg"
    chronic = gpd.read_file(chronic_path) if chronic_path.exists() else gpd.GeoDataFrame(geometry=[], crs=grid.crs)
    wards_hvi = gpd.read_file(VECTORS / "wards_hvi.gpkg", layer="wards_hvi")
    # The HVI package carries the same ward geometries and is part of the
    # release; use it as the reproducible boundary source after a fresh clone.
    wards = wards_hvi
    _pipeline()
    _study_area(wards)
    _lulc_maps(grid)
    _area_chart()
    _transition_heatmap()
    _lst_maps(grid)
    _lst_class()
    _correlation_scatter()
    _hotspot_maps(grid, wards)
    _chronic_map(chronic, wards)
    _shap_figures(grid)
    _hvi_map(wards_hvi)
    _scenario()
    _db_timing()
    _accuracy_card()
    print(f"Wrote 15 figures to {FIGURES.relative_to(ROOT)}")


def _metric(key: str) -> object:
    values = json.loads((ROOT / "results/metrics.json").read_text())
    value = values.get(key)
    return value.get("value") if isinstance(value, dict) else value


def update_readme() -> None:
    area = pd.read_csv(TABLES / "area_by_class.csv")
    built = area.loc[area["class"] == 1].set_index("year")["area_km2"]
    lst = pd.read_csv(TABLES / "lst_summary.csv").set_index("year")
    cv = pd.read_csv(TABLES / "driver_cv.csv").groupby("model").mean(numeric_only=True)
    hvi = pd.read_csv(TABLES / "hvi_top10.csv").iloc[0]
    content = f"""
## Phase 6 results and release

**Live dashboard:** [HeatScape Bengaluru Earth Engine App](https://headscape-bengaluru.projects.earthengine.app/view/heatscape-bengaluru)

| Headline result | Value | Interpretation |
|---|---:|---|
| Proxy built class area, 1995 → 2025 | {built.loc[1995]:.1f} → {built.loc[2025]:.1f} km² | GHSL / spectral-rule classes; not independently validated |
| Mean Landsat LST, 1995 → 2025 | {lst.loc[1995, 'mean_c']:.1f} → {lst.loc[2025, 'mean_c']:.1f} °C | Three-year Jan–Apr surface temperature composites; not air temperature |
| 2025 Random Forest spatial CV | R² {cv.loc['RandomForest', 'r2']:.3f}; RMSE {cv.loc['RandomForest', 'rmse_c']:.2f} °C | Predictive association; not causal |
| Highest baseline ward HVI | {hvi['ward_name']} ({hvi['hvi']:.2f}) | Relative ranking, not health-outcome validated |

### Figures

![Four-epoch proxy land-cover maps](reports/figures/fig03_lulc_four_epochs.png)

![Four-epoch Landsat surface-temperature maps](reports/figures/fig06_lst_four_epochs.png)

![Ward Heat Vulnerability Index](reports/figures/fig12_hvi_map_top10.png)

All 15 numbered figures and supplementary Figure 11b are in [`reports/figures/`](reports/figures/). Figure maps show 500 m cell summaries derived from the project outputs; original 30 m imagery remains hosted in Earth Engine.

### Reproduction

**Reproduction scope:** packaged tables, vectors, figures, and report can be inspected; figures regenerate from the repository outputs. Full reruns have external prerequisites: `make phase1`, `phase2`, `phase3`, and `phase4-grid` need authenticated Earth Engine access; Phase 2's supervised workflow additionally needs manual point files, which were not created. Phase 1 fetches ward/OSM sources. PostGIS stages need Docker, a database, and OSM input vectors; the complete OSM source vectors are not bundled. Start with `conda env create -f environment.yml`, `conda activate heatscape`, `python -m pip install -e . --no-deps`, copy `.env.example` to `.env`, and follow the relevant phase notes. The public App being viewable does not imply exports can be rerun without an authenticated GEE project.

**Full-workflow reproduction:** requires Earth Engine authentication and project registration, current catalog access, OSM source vectors, Docker/PostGIS, and the Python stack. Manual labels were skipped for this submission, so the current LULC products are proxies and the supervised classification/accuracy gate is not complete.

### Data, licenses, and limits

- Landsat Collection 2 Level-2 surface temperature and reflectance are accessed through Earth Engine; surface temperature uses the USGS scale/offset and represents surface skin temperature ([USGS product notes](https://www.usgs.gov/landsat-missions/landsat-collection-2-surface-temperature)).
- GHSL, WorldCover/Dynamic World, WorldPop, SRTM, and MODIS are catalogued in the Google Earth Engine Data Catalog; cite the collection-specific terms when reusing a source layer.
- OpenStreetMap contributors are credited under the [ODbL](https://www.openstreetmap.org/copyright). OSM source vectors are not bundled in this release.
- Ward boundaries are the 2025 GBA delimitation source identified in `config/config.yaml`; the same modern boundaries are applied retrospectively.
- Negative SUHI from the current reference-ring definition is reported as anomalous and provisional. HVI is relative and unvalidated against health outcomes. The 2035 scenario is a coarse statistical association, not a physical forecast. See [phase notes](results/tables/phase3_notes.md), [Phase 4](results/tables/phase4_notes.md), and [Phase 5](results/tables/phase5_notes.md).

### Citation and release status

See [`CITATION.cff`](CITATION.cff) and [`reports/final_report.pdf`](reports/final_report.pdf). Zenodo DOI: **not yet assigned**; the release package is prepared locally and requires an owner upload and publication. Do not cite a DOI until Zenodo issues one.

**Team:** student project team. Add agreed member names and contributions before submission; no individual roles are inferred here.
""".strip()
    readme = ROOT / "README.md"
    text = readme.read_text()
    start = text.find("\n## Phase 6 results and release\n")
    if start >= 0:
        text = text[:start]
    readme.write_text(text.rstrip() + "\n\n" + content + "\n")


def _report_and_claims() -> None:
    area = pd.read_csv(TABLES / "area_by_class.csv")
    lst = pd.read_csv(TABLES / "lst_summary.csv")
    corr = pd.read_csv(TABLES / "correlations.csv")
    modis = pd.read_csv(TABLES / "modis_check.csv")
    hot = pd.read_csv(TABLES / "hotspot_summary.csv")
    cv = pd.read_csv(TABLES / "driver_cv.csv")
    shap = pd.read_csv(TABLES / "shap_importance.csv")
    hvi = pd.read_csv(TABLES / "hvi_top10.csv")
    sensitivity = pd.read_csv(TABLES / "hvi_sensitivity.csv")
    scenario = pd.read_csv(TABLES / "ml_scenario_2035.csv")
    scenario_backtest = pd.read_csv(TABLES / "ml_scenario_backtest.csv").iloc[0]
    db = pd.read_csv(TABLES / "db_timing.csv")
    backtest = pd.read_csv(TABLES / "backtest.csv").iloc[0]
    built = area.loc[area["class"] == 1].set_index("year")["area_km2"]
    tree = area.loc[area["class"] == 2].set_index("year")["area_km2"]
    mean_lst = lst.set_index("year")["mean_c"]
    lst_classes = pd.read_csv(TABLES / "lst_by_class.csv")
    built_lst = lst_classes.loc[lst_classes["class"] == 1].set_index("year")["mean_lst_c"]
    tree_lst = lst_classes.loc[lst_classes["class"] == 2].set_index("year")["mean_lst_c"]
    built_minus_tree = built_lst - tree_lst
    mod = modis.set_index("year")
    ols = cv.query("model == 'OLS'")
    rf = cv.query("model == 'RandomForest'")
    metrics = json.loads((ROOT / "results/metrics.json").read_text())
    ols_adjusted_r2 = float(metrics["ols.adjusted_r2"]["value"])
    top = ", ".join(shap.head(5).feature)
    topwards = ", ".join(hvi.head(5).ward_name)
    lndvi = corr.query("pair == 'lst_ndvi'").set_index("year")["pearson_r"]
    moran = hot.set_index("year")["moran_i"]
    suhi = pd.read_csv(TABLES / "suhi.csv").set_index("year")["suhi_c"]
    scenario_bau = scenario.query("scenario == 'bau'").iloc[0]
    scenario_green = scenario.query("scenario == 'g20'").iloc[0]
    q1 = db.query("query_id == 'Q1'").set_index("indexed").median_ms
    q2 = db.query("query_id == 'Q2'").set_index("indexed").median_ms
    report = f"""# HeatScape Bengaluru: land-cover change, surface heat, and ward vulnerability (1995–2025)

**Project report · 3 December 2026 · Student project team**

## Abstract

This project assembled a cloud-to-database geospatial workflow to examine four dry-season epochs of land cover and Landsat land-surface temperature (LST) across Greater Bengaluru. The 2025 Greater Bengaluru Authority ward boundaries define the current study geography and are used consistently for historical summaries. Across the satellite analysis AOI, the provisional built class increases from {built.loc[1995]:.1f} km² in 1995 to {built.loc[2025]:.1f} km² in 2025; the provisional tree class changes from {tree.loc[1995]:.1f} to {tree.loc[2025]:.1f} km². Mean LST is {mean_lst.loc[1995]:.1f} °C in the 1995 composite and {mean_lst.loc[2025]:.1f} °C in the 2025 composite. These are surface temperatures, not air temperatures. Manual reference labels and independent LULC validation were skipped for the submission deadline, so land-cover classes and class-dependent findings are proxy results, not validated classification estimates. Moran's I indicates spatial clustering in all epochs; the strict chronic-hotspot set is empty. The 2025 random-forest driver model obtains mean spatial-fold R² {rf.r2.mean():.3f} and RMSE {rf.rmse_c.mean():.2f} °C, which describes predictive association rather than causation. The ward HVI is a relative screening index. The 2035 outputs are coarse cell-level scenarios, not physical forecasts. The project delivers a public Earth Engine dashboard, reproducible analysis scripts, and a locally prepared release package.

## 1. Introduction

Urban land conversion can alter surface energy balance and the distribution of heat exposure. Bengaluru research has previously examined urban growth and LST using satellite observations; this project does not claim to be the first such study. Its contribution is an integrated, inspectable workflow joining multi-epoch remote sensing, spatial statistics, model explanation, a relative ward screening index, spatial database queries, a scenario demonstration, and a public dashboard.

The questions are: (1) how do proxy land-cover fractions differ across 1995, 2005, 2015, and 2025? (2) how do Landsat surface-temperature summaries and vegetation associations vary across those composites? (3) where are statistically clustered hot cells? (4) which available cell features help predict 2025 LST? (5) how can ward screening and illustrative land-cover scenarios be exposed to users?

![End-to-end workflow](figures/fig01_pipeline.png)

## 2. Study area and data

The analysis uses the union of 369 final 2025 GBA wards and an 8 km analysis buffer for satellite processing. The 500 m grid contains 3,046 cells clipped to the ward union. The same contemporary ward geometry is used for every historical epoch; historical ward results therefore describe today's boundary geography, not historical administrative boundaries.

![Study area and ward boundaries](figures/fig02_study_area.png)

Landsat Collection 2 Level-2 imagery is composited over January–April multi-year windows around each epoch. Earth Engine assets remain cloud-hosted. LST is derived from the surface-temperature band using the collection scale and offset described by USGS ([product documentation](https://www.usgs.gov/landsat-missions/landsat-collection-2-surface-temperature)). Inputs also include GHSL built-surface history, spectral indices, terrain, WorldPop, MODIS for cross-checking, and OSM parks, water and road-source features. OSM attribution is © OpenStreetMap contributors, available under ODbL. The ward boundary source and exact inputs are recorded in `config/config.yaml` and `project_idea.md`.

## 3. Methods

### 3.1 Composites and indices

Cloud-masked, scaled Landsat scenes are composited for four nominal epochs using multi-year January–April windows. NDVI, NDBI and MNDWI summarize vegetation, built surfaces, and water-related reflectance patterns. Epoch differences can reflect sensor generations and acquisition conditions as well as land change.

### 3.2 Provisional land-cover mapping and change

The planned manual labels and supervised Random Forest LULC validation were not completed. At the owner's request, deadline fallback maps instead classify built-up using GHSL built surface of at least 5,000 m² per native 100 m cell, then apply NDVI/MNDWI rules to other classes. The 30 m image products are summarized to class fractions and majority classes on the 500 m grid for downstream analyses. This fallback has no independent accuracy assessment. The reported transitions are therefore changes in proxy categories and can reflect rule behavior, source resolution, and sensor differences.

### 3.3 LST, SUHI, and associations

LST is Landsat land-surface skin temperature in degrees Celsius. It is not 2 m air temperature, human heat exposure, or a continuous annual climate trend. The project computes epoch summaries and compares Landsat with 1 km MODIS observations where available. SUHI is calculated from the current built mask and a non-built/non-water reference ring. The resulting values are negative in all epochs: {', '.join(f'{int(y)} {suhi.loc[y]:.2f} °C' for y in YEARS)}. This is anomalous under the chosen definition and is retained as a diagnostic; no conclusion that the urban core is cooler is drawn. Class-wise LST uses the unvalidated proxy labels. Correlations are bivariate and do not establish causal cooling effects.

### 3.4 Spatial statistics and driver model

Global Moran's I and local Getis–Ord Gi* use a 500 m grid and queen contiguity; islands are repaired by nearest-neighbor links. Gi* uses the documented PySAL default self-weight for the row-standardized weights. The strict chronic criterion requires hot95+ status in all four epochs. The driver analysis uses 5 km spatial GroupKFold cross-validation, VIF-screened OLS, a Random Forest regression, and TreeSHAP. Predictors include spectral indices, class fractions, terrain, population, roads, and distances to water/parks. SHAP values explain model predictions and are not causal effects. A previous road-density audit removed non-line OSM geometries from road length; the corrected line-only metric was propagated through downstream analyses.

### 3.5 Ward HVI and scenarios

HVI combines normalized heat exposure, population-density sensitivity, and inverse green/blue adaptive capacity with equal baseline weights. Grid/ward intersection areas provide weights. Sensitivity variants change the component weights. HVI is a relative ranking without health-outcome validation. The 2035 scenario uses 500 m cell-level class proportions, Markov transition rates, a suitability model, and a statistical LST association model. It is an illustrative scenario, not a physical climate or urban-growth forecast.

### 3.6 Spatial database and dashboard

PostGIS stores ward, grid, annual cell, and OSM features with EPSG:4326 and EPSG:32643 geometries. GiST benchmark comparisons use five runs per query with the first run discarded. At this small data scale, results are workload-specific. The public Earth Engine App supports layer/year selection and swipe comparison and displays the HVI ranking: [open HeatScape Bengaluru](https://headscape-bengaluru.projects.earthengine.app/view/heatscape-bengaluru).

## 4. Results

### 4.1 Provisional land-cover change

The proxy built class rises from {built.loc[1995]:.2f} km² to {built.loc[2025]:.2f} km²; this is a {built.loc[2025] - built.loc[1995]:.2f} km² difference between proxy outputs, not an independently validated built-up gain estimate. Proxy tree area changes from {tree.loc[1995]:.2f} to {tree.loc[2025]:.2f} km². Fig. 3 and Fig. 4 show the 500 m majority-class maps and area summaries. Fig. 5 shows the full-period proxy transition matrix.

![Proxy land cover](figures/fig03_lulc_four_epochs.png)

![Proxy class area](figures/fig04_area_by_class.png)

![Proxy transitions](figures/fig05_transition_heatmap_1995_2025.png)

### 4.2 Surface temperature

Mean Landsat LST summaries are {', '.join(f'{int(r.year)} {r.mean_c:.2f} °C' for r in lst.itertuples())}. The 5th–95th percentile ranges are {', '.join(f'{int(r.year)} {r.p5_c:.1f}–{r.p95_c:.1f} °C' for r in lst.itertuples())}. These composite summaries are not a continuous warming series. Mean built-minus-tree LST gaps from the proxy classes are {', '.join(f'{int(year)} {built_minus_tree.loc[year]:.1f} °C' for year in YEARS)}; they remain exploratory because labels are proxies.

![LST maps](figures/fig06_lst_four_epochs.png)

![LST by proxy class](figures/fig07_lst_by_class.png)

The LST–NDVI Pearson correlations are {', '.join(f'{int(y)} r={lndvi.loc[y]:.2f}' for y in YEARS)}. They are negative in these samples, consistent with an association between higher vegetation index and lower surface temperature, but confounding and correlated indices prevent causal interpretation.

![LST and NDVI samples](figures/fig08_lst_ndvi_scatter.png)

The MODIS cross-check reports Pearson r / Landsat-minus-MODIS bias / RMSE of {', '.join(f'{int(y)} {mod.loc[y, "pearson_r"]:.2f} / {mod.loc[y, "bias_landsat_minus_modis_c"]:.2f} / {mod.loc[y, "rmse_c"]:.2f} °C' for y in mod.index)}. MODIS begins after 1995, so no 1995 comparison is reported. Sensor resolution, timing, and compositing differ.

### 4.3 Hotspots

Moran's I is {', '.join(f'{int(y)} {moran.loc[y]:.3f}' for y in YEARS)}, with permutation p=0.001 in each epoch. The hot95+ cell counts are {', '.join(f'{int(r.year)} {int(r.hot95_cells)}' for r in hot.itertuples())}. No grid cell is hot95+ in all four epochs; thus no chronic cell satisfies the strict definition. Local significance categories are exploratory and subject to multiple-testing risk.

![Gi* maps](figures/fig09_gi_hotspots_4epochs.png)

![Chronic hotspot screening](figures/fig10_chronic_hotspots.png)

### 4.4 LST driver associations

Spatial CV gives OLS mean R² {ols.r2.mean():.3f}, RMSE {ols.rmse_c.mean():.2f} °C, and adjusted R² {ols_adjusted_r2:.3f}; Random Forest mean R² {rf.r2.mean():.3f} and RMSE {rf.rmse_c.mean():.2f} °C. The top mean-absolute SHAP predictors are {top}. The RF improvement over OLS is modest (ΔR² {rf.r2.mean()-ols.r2.mean():.3f}; RMSE change {rf.rmse_c.mean()-ols.rmse_c.mean():+.2f} °C). Spatial cross-validation is more appropriate than random splitting for spatially clustered observations, but model fit does not validate LULC proxy inputs or imply causality.

![SHAP importance](figures/fig11_shap_importance.png)

Supplementary SHAP dependence views: [open Figure 11b](figures/fig11b_shap_dependence.png).

### 4.5 Ward screening and 2035 scenario

The five highest baseline HVI wards are {topwards}. HVI sensitivity rank correlations against the baseline are {', '.join(f'{r.scenario} Spearman r={r.spearman_rho:.3f}, top-10 overlap={int(r.baseline_top10_overlap)}/10' for r in sensitivity.itertuples())}. Treat the ranking as relative screening; it is not validated against health outcomes.

![Ward HVI](figures/fig12_hvi_map_top10.png)

The updated scenario uses historical proxy-majority transitions from 1995–2005, 2005–2015, and 2015–2025 to estimate one more decade of built-cell growth and a spatial suitability model to rank candidate cells. The 2025 LST Random Forest then estimates the effect of changing land-cover features, while other 2025 context is held fixed. This projects 98 new built cells; its back-test for 2015–2025 allocated 121 cells against 41 observed, with 13 hits, 28 misses, 108 false alarms, and Figure of Merit {scenario_backtest.figure_of_merit:.3f}, so both growth counts and locations are weakly validated. The Green 20% case changes {scenario_green.green_target_km2:.2f} km² from built to tree within cells selected as hot and low-tree, and not across 20% of the whole city. The modelled grid mean changes are {scenario_bau.delta_vs_2025_c:+.3f} °C under BAU and {scenario_green.delta_vs_2025_c:+.3f} °C under Green 20%. These values are much smaller than the 2025 driver model's {rf.rmse_c.mean():.2f} °C spatial-CV RMSE. The 2035 map shows modelled cell-level change from the 2025 observation; it is a land-cover what-if, not a reliable physical or climate forecast. The dashboard uses a zoomed color scale to make this small modeled signal visible; do not treat pixel contrast as confidence.

![Illustrative scenario](figures/fig13_scenario_2035.png)

### 4.6 Database benchmark

For query Q1 the median was {q1.loc[False]:.3f} ms without GiST and {q1.loc[True]:.3f} ms with GiST; Q2 was {q2.loc[False]:.3f} and {q2.loc[True]:.3f} ms. Other queries also show small workload-dependent differences. There is no general index-speedup claim from this small project database.

![PostGIS timings](figures/fig14_db_timing.png)

## 5. Validation and deviations

Phase 1 alignment checks passed for 13 Earth Engine raster assets and three native-grid WorldPop assets. The owner reports visual inspection of the four epochs. Phase 3 local checks passed (9); Phase 4 checks passed (8 plus generated-output validation for 12,184 cell-year rows, 3,046 cells and 369 wards); Phase 5 checks passed (6). MODIS provides an independent coarse-resolution temperature comparison for 2005–2025, not LULC validation. Spatial cross-validation evaluates prediction over held-out spatial blocks. The planned supervised LULC confusion matrices cannot be provided because manual reference points were skipped.

![Accuracy status](figures/fig15_accuracy_table.png)

## 6. Discussion

The workflow's strongest contribution is operational integration: the same ward geography connects Earth Engine-derived indicators, 500 m spatial analysis, model summaries, PostGIS and a public dashboard. The outputs identify spatial structure and relative screening priorities, but the evidence does not support strong land-cover change or health-risk claims. The proxy LULC maps may have class confusion and resolution mismatch. The negative SUHI under the selected reference ring shows that a metric definition and fringe composition can materially affect interpretation. The zero chronic-hotspot count is a strict persistence result, not evidence that no neighborhood is ever hot. GiST timing effects are too small and mixed to generalize. The coarse scenario changes produce negligible predicted temperature differences compared with model error.

## 7. Limitations

1. Manual historical training labels and independent 2025 validation labels were skipped for the deadline; no OA, Kappa, producer/user accuracy or F1 is available.
2. LULC uses GHSL threshold and index rules, including scale mismatch between native 100 m built history and 30 m Landsat features.
3. LST is satellite surface skin temperature at overpass time, not air temperature, thermal comfort, or annual mean temperature.
4. Sensor generations and acquisition dates differ across epochs; the selected reference ring gives negative SUHI values.
5. OSM coverage/completeness varies. OSM buildings were excluded due laptop memory constraints; road density uses line geometries only.
6. HVI is relative and lacks health-outcome validation. HVI uses contemporary wards and static 2025 population context.
7. The scenario is based on 500 m cell classes, a small back-test, and a statistical LST model; it is not a physical forecast.
8. Earth Engine raster assets remain cloud-hosted; the local public release contains derived vectors/tables and figures, not the full 30 m raster stack.

## 8. Conclusion and next steps

HeatScape Bengaluru demonstrates a reproducible open-data workflow and public dashboard for exploring multi-epoch surface heat and related spatial indicators. Results should be used as an exploratory screening product. The next scientific priority is independent reference labeling and LULC validation; other priorities are reviewing the SUHI reference ring, adding health or air-temperature data, and testing the workflow with additional city boundaries.

## References

1. Gorelick, N. et al. (2017). Google Earth Engine: Planetary-scale geospatial analysis for everyone. *Remote Sensing of Environment*, 202, 18–27.
2. Ermida, S. L. et al. (2020). Google Earth Engine open-source code for land surface temperature estimation from the Landsat series. *Remote Sensing*, 12(9), 1471.
3. Brown, C. F. et al. (2022). Dynamic World, Near real-time global 10 m land use land cover mapping. *Scientific Data*, 9, 251.
4. [Understanding the Linkage between Urban Growth and Land Surface Temperature—A Case Study of Bangalore City, India](https://doi.org/10.3390/rs14174241). *Remote Sensing* (2022), 14(17), 4241.
5. USGS, [Landsat Collection 2 Surface Temperature product documentation](https://www.usgs.gov/landsat-missions/landsat-collection-2-surface-temperature).

## Reproduction appendix

Use `environment.yml`, `.env.example`, and the documented Make targets. Packaged figures regenerate from the released summary tables and GeoPackages. Full reruns require Earth Engine authentication for remote-sensing reductions, OSM source vectors for the complete database load, and Docker/PostGIS for database operations. Phase 2's current outputs are fallback proxies. The GEE App source is `gee/04_dashboard_app.js`.

"""
    report_dir = ROOT / "reports"
    report_dir.mkdir(parents=True, exist_ok=True)
    source = report_dir / "final_report.md"
    source.write_text(report)
    subprocess.run(["pandoc", str(source), "--from=markdown", "--pdf-engine=xelatex",
                    "-V", "geometry:margin=0.72in", "-V", "fontsize=10pt",
                    "--resource-path=reports", "-o", str(report_dir / "final_report.pdf")],
                   check=True, cwd=ROOT)

    claims: list[dict[str, str]] = []
    def add(claim: str, value: object, file: str, key: str,
            script: str = "scripts/60_make_figures.py",
            verified_by: str = "generated from existing project output") -> None:
        claims.append({"claim": claim, "value": str(value), "source_file": file,
                       "source_key": key, "script": script,
                       "verified_by": verified_by})
    for year in YEARS:
        add(f"Provisional built class area in {year} (km2)", f"{built.loc[year]:.4f}", "results/tables/area_by_class.csv", f"year={year}, class=1, area_km2")
        add(f"Provisional tree class area in {year} (km2)", f"{tree.loc[year]:.4f}", "results/tables/area_by_class.csv", f"year={year}, class=2, area_km2")
        row = lst.query("year == @year").iloc[0]
        add(f"Mean Landsat LST {year} (C)", f"{row.mean_c:.4f}", "results/tables/lst_summary.csv", f"year={year}, mean_c")
        add(f"LST p5 {year} (C)", f"{row.p5_c:.4f}", "results/tables/lst_summary.csv", f"year={year}, p5_c")
        add(f"LST p95 {year} (C)", f"{row.p95_c:.4f}", "results/tables/lst_summary.csv", f"year={year}, p95_c")
        add(f"Proxy built-minus-tree LST {year} (C)", f"{built_minus_tree.loc[year]:.4f}", "results/tables/lst_by_class.csv", f"year={year}, class=1 mean_lst_c minus class=2 mean_lst_c")
        add(f"LST-NDVI Pearson r {year}", f"{lndvi.loc[year]:.4f}", "results/tables/correlations.csv", f"year={year}, pair=lst_ndvi, pearson_r")
        add(f"Global Moran I {year}", f"{moran.loc[year]:.4f}", "results/tables/hotspot_summary.csv", f"year={year}, moran_i")
        hot_row = hot.query("year == @year").iloc[0]
        add(f"Moran permutation p {year}", hot_row.moran_p_sim, "results/tables/hotspot_summary.csv", f"year={year}, moran_p_sim")
        add(f"Gi* hot95 cell count {year}", int(hot_row.hot95_cells), "results/tables/hotspot_summary.csv", f"year={year}, hot95_cells")
        if year in mod.index:
            add(f"Landsat vs MODIS RMSE {year} (C)", f"{mod.loc[year, 'rmse_c']:.4f}", "results/tables/modis_check.csv", f"year={year}, rmse_c")
            add(f"Landsat-MODIS sample count {year}", int(mod.loc[year, "n_cells"]), "results/tables/modis_check.csv", f"year={year}, n_cells")
    add("OLS adjusted R2", f"{ols_adjusted_r2:.5f}", "results/metrics.json", "ols.adjusted_r2")
    for model_name in ["OLS", "RandomForest"]:
        part = cv.query("model == @model_name")
        add(f"{model_name} spatial CV mean R2", f"{part.r2.mean():.5f}", "results/tables/driver_cv.csv", f"model={model_name}, r2 mean")
        add(f"{model_name} spatial CV mean RMSE C", f"{part.rmse_c.mean():.5f}", "results/tables/driver_cv.csv", f"model={model_name}, rmse_c mean")
    for i, row in hvi.head(10).iterrows():
        add(f"HVI ward rank {int(row['rank'])}", f"{row['ward_name']} (HVI {row['hvi']:.4f})", "results/tables/hvi_top10.csv", f"rank={int(row['rank'])}, ward_name, hvi")
    for row in sensitivity.itertuples():
        add(f"HVI sensitivity Spearman r {row.scenario}", f"{row.spearman_rho:.4f}", "results/tables/hvi_sensitivity.csv", f"scenario={row.scenario}, spearman_rho")
        add(f"HVI sensitivity top-10 overlap {row.scenario}", f"{int(row.baseline_top10_overlap)}/10", "results/tables/hvi_sensitivity.csv", f"scenario={row.scenario}, baseline_top10_overlap")
    add("2035 BAU built area (km2)", f"{scenario_bau.built_km2:.4f}", "results/tables/ml_scenario_2035.csv", "scenario=bau, built_km2")
    add("2035 BAU modelled delta LST (C)", f"{scenario_bau.delta_vs_2025_c:.6f}", "results/tables/ml_scenario_2035.csv", "scenario=bau, delta_vs_2025_c")
    add("2035 green20 modelled delta LST (C)", f"{scenario_green.delta_vs_2025_c:.6f}", "results/tables/ml_scenario_2035.csv", "scenario=g20, delta_vs_2025_c")
    add("2035 growth back-test Figure of Merit", f"{scenario_backtest.figure_of_merit:.5f}", "results/tables/ml_scenario_backtest.csv", "prediction_interval=2015-2025, figure_of_merit")
    for row in scenario.itertuples():
        add(f"2035 {row.scenario} modelled mean LST (C)", f"{row.mean_lst_c:.6f}",
            "results/tables/ml_scenario_2035.csv", f"scenario={row.scenario}, mean_lst_c")
        add(f"2035 {row.scenario} modelled change from 2025 (C)", f"{row.delta_vs_2025_c:.6f}",
            "results/tables/ml_scenario_2035.csv", f"scenario={row.scenario}, delta_vs_2025_c")
    add("Back-test Figure of Merit", backtest.get("fom", "see backtest.csv"), "results/tables/backtest.csv", "fom")
    for year in YEARS:
        add(f"Provisional SUHI {year} (C)", f"{suhi.loc[year]:.5f}", "results/tables/suhi.csv", f"year={year}, suhi_c")
    for year in mod.index:
        add(f"Landsat-MODIS Pearson r {int(year)}", f"{mod.loc[year, 'pearson_r']:.5f}", "results/tables/modis_check.csv", f"year={int(year)}, pearson_r")
        add(f"Landsat-MODIS bias {int(year)} (C)", f"{mod.loc[year, 'bias_landsat_minus_modis_c']:.5f}", "results/tables/modis_check.csv", f"year={int(year)}, bias_landsat_minus_modis_c")
    add("Analysis wards", _metric("n_wards"), "results/metrics.json", "n_wards")
    add("500 m grid cells", _metric("grid.n_cells"), "results/metrics.json", "grid.n_cells")
    add("Core AOI area km2", f"{float(_metric('aoi_core_area_km2')):.4f}", "results/metrics.json", "aoi_core_area_km2")
    add("Phase 3 check count passed", "9", "PROGRESS.md", "T-3.7 output checks passed (owner-reported run)", "owner run; scripts/60_make_figures.py", "owner-reported terminal output; documented in PROGRESS.md")
    add("Phase 4 automated check count passed", "8", "PROGRESS.md", "Gate 4 verification entry (owner-reported run)", "owner run; scripts/60_make_figures.py", "owner-reported terminal output; documented in PROGRESS.md")
    add("Phase 5 check count passed", "6", "PROGRESS.md", "Gate 5 verification entry (owner-reported run)", "owner run; scripts/60_make_figures.py", "owner-reported terminal output; documented in PROGRESS.md")
    add("PostGIS Q1 median without GiST (ms)", f"{q1.loc[False]:.4f}", "results/tables/db_timing.csv", "query_id=Q1, indexed=false, median_ms")
    add("PostGIS Q1 median with GiST (ms)", f"{q1.loc[True]:.4f}", "results/tables/db_timing.csv", "query_id=Q1, indexed=true, median_ms")
    add("PostGIS Q2 median without GiST (ms)", f"{q2.loc[False]:.4f}", "results/tables/db_timing.csv", "query_id=Q2, indexed=false, median_ms")
    add("PostGIS Q2 median with GiST (ms)", f"{q2.loc[True]:.4f}", "results/tables/db_timing.csv", "query_id=Q2, indexed=true, median_ms")
    cfg = load_config()
    add("Nominal epoch set", ", ".join(map(str, cfg["epochs"].keys())), "config/config.yaml", "epochs keys")
    add("LULC class count", len(cfg["lulc"]["classes"]), "config/config.yaml", "lulc.classes")
    add("Landsat pixel size (m)", cfg["pixel_size_m"], "config/config.yaml", "pixel_size_m")
    add("Analysis grid cell size (m)", cfg["grid"]["cell_size_m"], "config/config.yaml", "grid.cell_size_m")
    add("Satellite analysis buffer (km)", cfg["aoi"]["buffer_km"], "config/config.yaml", "aoi.buffer_km")
    add("GHSL built threshold (m2 per native cell)", cfg["lulc"]["proxy_thresholds"]["ghsl_built_surface_min_m2"], "config/config.yaml", "lulc.proxy_thresholds.ghsl_built_surface_min_m2")
    add("Spatial CV block size (m)", 5000, "src/heatscape/drivers.py", "spatial_groups default block_m")
    add("Spatial CV fold count", cfg["drivers"]["cv_folds"], "config/config.yaml", "drivers.cv_folds")
    add("Landsat dry-season months", ", ".join(map(str, cfg["season"]["months"])), "config/config.yaml", "season.months")
    pd.DataFrame(claims).to_csv(report_dir / "claim_register.csv", index=False)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--readme", action="store_true", help="refresh the README results section only")
    parser.add_argument("--report", action="store_true", help="generate report markdown/PDF and claim register")
    args = parser.parse_args()
    if args.readme:
        update_readme()
    elif args.report:
        _report_and_claims()
    else:
        make_figures()
        _report_and_claims()
        update_readme()
    print("Phase 6 figure/report documentation generation complete")


if __name__ == "__main__":
    main()
