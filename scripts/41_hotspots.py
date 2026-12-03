"""Calculate global Moran's I, local Gi*, and persistent heat hotspots."""

from __future__ import annotations

import argparse

import geopandas as gpd
import pandas as pd

from heatscape.config import ROOT, load_config
from heatscape.metrics import log_metric
from heatscape.spatial_stats import run_year

GRID_PATH = ROOT / "data/processed/vectors/grid_500m.gpkg"
SUMMARY_PATH = ROOT / "results/tables/hotspot_summary.csv"
CHRONIC_PATH = ROOT / "data/processed/vectors/chronic_hotspots.gpkg"


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--permutations", type=int, help="Override configured permutation count")
    args = parser.parse_args()
    cfg = load_config()
    grid = gpd.read_file(GRID_PATH, layer="grid")
    years = [int(year) for year in cfg["epochs"]]
    permutations = args.permutations or int(cfg["hotspots"]["permutations"])
    seed = int(cfg["seed"])
    confidence = cfg["hotspots"]["confidence_levels"]
    summaries = []

    for year in years:
        column = f"lst_mean_{year}"
        if column not in grid:
            raise SystemExit(f"Missing {column}; run scripts/40_build_grid_features.py first")
        valid = grid.loc[grid[column].notna()].copy().reset_index(drop=True)
        moran, z, p, classes, islands = run_year(
            valid, column, permutations=permutations, seed=seed, confidence=confidence
        )
        valid[f"gi_z_{year}"] = z
        valid[f"gi_p_{year}"] = p
        valid[f"hot_class_{year}"] = classes
        grid = grid.drop(columns=[f"gi_z_{year}", f"gi_p_{year}", f"hot_class_{year}"],
                         errors="ignore").merge(
            valid[["cell_id", f"gi_z_{year}", f"gi_p_{year}", f"hot_class_{year}"]],
            on="cell_id", how="left", validate="one_to_one",
        )
        hot95 = int(pd.Series(classes).isin(["hot95", "hot99"]).sum())
        hot90 = int(pd.Series(classes).isin(["hot90", "hot95", "hot99"]).sum())
        summaries.append({"year": year, "n_cells": len(valid), "islands_repaired": len(islands),
                          "moran_i": float(moran.I), "moran_p_sim": float(moran.p_sim),
                          "hot95_cells": hot95, "hot90_cells": hot90})
        log_metric(f"moran.I.{year}", float(moran.I), "Queen weights; islands connected to 8 nearest cells")
        log_metric(f"moran.p.{year}", float(moran.p_sim), f"Permutation p-value; {permutations} permutations")
        log_metric(f"hotspot.count_hot95.{year}", hot95, "Gi* hot95 plus hot99 cells")
        print(f"{year}: Moran I={moran.I:.4f}, p={moran.p_sim:.4g}; "
              f"hot95+={hot95}, islands repaired={len(islands)}")

    hot_columns = [f"hot_class_{year}" for year in years]
    grid["hot_epochs"] = grid[hot_columns].isin(["hot95", "hot99"]).sum(axis=1)
    min_epochs = int(cfg["hotspots"]["chronic_min_epochs"])
    grid["chronic_hot"] = grid["hot_epochs"] >= min_epochs
    grid["persistent_hot"] = grid["hot_epochs"] >= 3
    chronic = grid.loc[grid["chronic_hot"]].copy()
    persistent_count = int(grid["persistent_hot"].sum())
    chronic_area = float(chronic["cell_area_m2"].sum() / 1_000_000)
    for key, value, note in (
        ("chronic.n_cells", len(chronic), f"hot95+ in at least {min_epochs} epochs"),
        ("chronic.area_km2", chronic_area, "Sum of clipped core cell areas"),
        ("persistent.n_cells", persistent_count, "hot95+ in at least three epochs"),
    ):
        log_metric(key, value, note)

    SUMMARY_PATH.parent.mkdir(parents=True, exist_ok=True)
    pd.DataFrame(summaries).to_csv(SUMMARY_PATH, index=False)
    if GRID_PATH.exists():
        GRID_PATH.unlink()
    grid.to_file(GRID_PATH, layer="grid", driver="GPKG", index=False)
    if CHRONIC_PATH.exists():
        CHRONIC_PATH.unlink()
    chronic.to_file(CHRONIC_PATH, layer="chronic_hotspots", driver="GPKG", index=False)
    print(f"Wrote {SUMMARY_PATH.relative_to(ROOT)}, {GRID_PATH.relative_to(ROOT)} and "
          f"{CHRONIC_PATH.relative_to(ROOT)}; chronic cells={len(chronic)}")


if __name__ == "__main__":
    main()
