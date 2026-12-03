"""Aggregate grid metrics to wards and calculate baseline/sensitivity HVI ranks."""

from __future__ import annotations

import pandas as pd
import geopandas as gpd
from scipy.stats import spearmanr

from heatscape.config import ROOT, load_config
from heatscape.hvi import add_hvi_components, hvi
from heatscape.metrics import log_metric

TABLES = ROOT / "results/tables"
GRID = ROOT / "data/processed/vectors/grid_500m.gpkg"
WARD_PATH = ROOT / "data/processed/vectors/wards_utm.gpkg"
OUT_GPKG = ROOT / "data/processed/vectors/wards_hvi.gpkg"


def _weighted_mean(frame: pd.DataFrame, column: str) -> float:
    valid = frame[column].notna() & frame["overlap_area_m2"].notna()
    if not valid.any():
        return float("nan")
    return float((frame.loc[valid, column] * frame.loc[valid, "overlap_area_m2"]).sum()
                 / frame.loc[valid, "overlap_area_m2"].sum())


def _ward_cell_overlaps(grid: gpd.GeoDataFrame, wards: gpd.GeoDataFrame) -> pd.DataFrame:
    """Return positive-area grid/ward intersections for area-weighted summaries."""
    cells = grid[["cell_id", "geometry"]].copy()
    ward_geometries = wards[["ward_id", "geometry"]].copy()
    pairs = gpd.sjoin(ward_geometries, cells, how="inner", predicate="intersects")
    ward_shape = wards.set_index("ward_id").geometry
    cell_shape = grid.set_index("cell_id").geometry
    pairs["overlap_area_m2"] = [
        float(ward_shape.loc[ward_id].intersection(cell_shape.loc[cell_id]).area)
        for ward_id, cell_id in zip(pairs["ward_id"], pairs["cell_id"])
    ]
    pairs = pairs.loc[pairs["overlap_area_m2"] > 0, ["ward_id", "cell_id", "overlap_area_m2"]]
    if pairs.duplicated(["ward_id", "cell_id"]).any():
        pairs = pairs.groupby(["ward_id", "cell_id"], as_index=False)["overlap_area_m2"].sum()
    return pairs


def main() -> None:
    cfg = load_config()
    TABLES.mkdir(parents=True, exist_ok=True)
    grid = gpd.read_file(GRID, layer="grid")
    annual = pd.read_csv(TABLES / "grid_features_long.csv")
    year = int(cfg["drivers"]["response_year"])
    annual = annual.loc[annual["year"] == year]
    required = {"ward_id", "cell_id", "lst_mean", "pop_density", "pct_tree", "pct_water"}
    missing = sorted(required - set(annual.columns))
    if missing:
        raise SystemExit(f"Missing HVI fields in grid features: {missing}")
    wards = gpd.read_file(WARD_PATH, layer="wards").to_crs("EPSG:32643")
    if "ward_id" not in wards:
        raise SystemExit("wards_utm.gpkg is missing ward_id")
    wards["ward_id"] = pd.to_numeric(wards["ward_id"], errors="coerce")
    overlaps = _ward_cell_overlaps(grid, wards)
    annual = annual.drop(columns=["ward_id", "cell_area_m2"], errors="ignore")
    annual = annual.merge(overlaps, on="cell_id", how="inner", validate="one_to_many")
    rows = []
    for ward_id, cells in annual.groupby("ward_id", sort=True):
        rows.append({
            "ward_id": ward_id,
            "exposure": _weighted_mean(cells, "lst_mean"),
            "sensitivity": _weighted_mean(cells, "pop_density"),
            "adaptive": _weighted_mean(cells.assign(adaptive=(cells["pct_tree"] + cells["pct_water"])),
                                       "adaptive"),
            "n_grid_cells": int(cells["cell_id"].nunique()),
        })
    stats = pd.DataFrame(rows)
    if stats["ward_id"].duplicated().any():
        raise RuntimeError("Ward aggregation produced duplicate ward IDs")
    stats = add_hvi_components(stats)
    result = wards.merge(stats, on="ward_id", how="left", validate="one_to_one")
    absent = result.loc[result["E"].isna(), "ward_id"].tolist()
    if absent:
        raise SystemExit(f"No valid grid observations for {len(absent)} wards: {absent[:10]}")

    scenarios = {"baseline": cfg["hvi"]["weights_baseline"],
                 **cfg["hvi"]["weights_sensitivity"]}
    for name, weights in scenarios.items():
        value_column = "hvi" if name == "baseline" else f"hvi_{name}"
        rank_column = "rank" if name == "baseline" else f"hvi_rank_{name}"
        result[value_column] = hvi(result, tuple(float(value) for value in weights))
        order = result.sort_values([value_column, "ward_id"], ascending=[False, True]).index
        result.loc[order, rank_column] = range(1, len(order) + 1)
        result[rank_column] = result[rank_column].astype(int)

    base_top = set(result.nsmallest(10, "rank")["ward_id"])
    stability_rows = []
    for name in cfg["hvi"]["weights_sensitivity"]:
        rank_name = f"hvi_rank_{name}"
        rho = float(spearmanr(result["rank"], result[rank_name])[0])
        top = set(result.nsmallest(10, rank_name)["ward_id"])
        overlap = len(base_top & top)
        stability_rows.append({"scenario": name, "spearman_rho": rho,
                               "baseline_top10_overlap": overlap})
        log_metric(f"hvi.rank_stability_spearman.{name}", rho, "Ward ranking vs equal-weight baseline")

    top10 = result.nsmallest(10, "rank").copy()
    top10["reason"] = top10.apply(
        lambda row: f"hot (E={row.E:.2f}), dense (S={row.S:.2f}), "
                    f"green/blue capacity (A={row.A:.2f})", axis=1
    )
    top10_fields = ["ward_id", "ward_name", "exposure", "sensitivity", "adaptive", "E", "S", "A",
                    "hvi", "rank", "hvi_rank_exposure_heavy", "hvi_rank_sensitivity_heavy",
                    "hvi_rank_capacity_heavy", "n_grid_cells", "reason"]
    top10[[name for name in top10_fields if name in top10.columns]].to_csv(
        TABLES / "hvi_top10.csv", index=False)
    pd.DataFrame(stability_rows).to_csv(TABLES / "hvi_sensitivity.csv", index=False)
    if OUT_GPKG.exists():
        OUT_GPKG.unlink()
    result.to_file(OUT_GPKG, layer="wards_hvi", driver="GPKG", index=False)
    log_metric("hvi.top10_wards", top10["ward_id"].tolist(), "Equal-weight baseline; higher HVI ranks first")
    log_metric("hvi.n_wards", len(result), "All intersecting 500 m cells weighted by grid/ward overlap area")
    print(f"Wrote {OUT_GPKG.relative_to(ROOT)}, hvi_top10.csv, and hvi_sensitivity.csv")
    print("Top wards: " + ", ".join(str(value) for value in top10["ward_id"].tolist()))


if __name__ == "__main__":
    main()
