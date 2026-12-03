"""Assemble a compact, attributed release package from derived project outputs."""

from __future__ import annotations

import hashlib
import json
import shutil
import zipfile
from pathlib import Path

from heatscape.config import ROOT

RELEASE = ROOT / "release"


def _copy(source: str, destination: str | None = None) -> bool:
    src = ROOT / source
    if not src.is_file():
        return False
    dst = RELEASE / (destination or source)
    dst.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(src, dst)
    return True


def main() -> None:
    RELEASE.mkdir(exist_ok=True)
    for child in RELEASE.iterdir():
        if child.is_dir():
            shutil.rmtree(child)
        elif child.name != ".gitkeep":
            child.unlink()

    included: list[str] = []
    tables = [
        "area_by_class.csv", "transition_1995_2005.csv", "transition_2005_2015.csv",
        "transition_2015_2025.csv", "transition_1995_2025.csv", "what_became_built_1995_2025.csv",
        "lst_summary.csv", "lst_by_class.csv", "suhi.csv", "correlations.csv", "modis_check.csv",
        "utfvi_class_area.csv", "hotspot_summary.csv", "shap_importance.csv", "driver_cv.csv",
        "vif.csv", "hvi_top10.csv", "hvi_sensitivity.csv", "scenario_2035.csv", "backtest.csv",
        "ml_scenario_2035.csv", "ml_scenario_backtest.csv",
        "db_timing.csv", "greening_priority.csv", "grid_features_long.csv",
    ]
    for name in tables:
        if _copy(f"results/tables/{name}", f"tables/{name}"):
            included.append(f"tables/{name}")
    vectors = [
        ("data/processed/vectors/grid_500m.gpkg", "vectors/grid_500m_hotspots.gpkg"),
        ("data/processed/vectors/chronic_hotspots.gpkg", "vectors/chronic_hotspots.gpkg"),
        ("data/processed/vectors/wards_hvi.gpkg", "vectors/wards_hvi.gpkg"),
        ("data/processed/vectors/backtest_2025_cells.gpkg", "vectors/backtest_2025_cells.gpkg"),
        ("data/processed/vectors/scenario_2035_grid.gpkg", "vectors/scenario_2035_grid.gpkg"),
        ("data/processed/vectors/scenario_ml_2035_grid.gpkg", "vectors/scenario_ml_2035_grid.gpkg"),
    ]
    for source, dest in vectors:
        if _copy(source, dest):
            included.append(dest)
    if _copy("data/training_points/points_2025_train_auto.csv", "training_points/points_2025_train_auto.csv"):
        included.append("training_points/points_2025_train_auto.csv")
    if _copy("reports/final_report.pdf", "documentation/final_report.pdf"):
        included.append("documentation/final_report.pdf")
    if _copy("reports/claim_register.csv", "documentation/claim_register.csv"):
        included.append("documentation/claim_register.csv")
    for source, dest in [
        ("reports/HeatScape_Bengaluru_Project_Guide.md", "documentation/HeatScape_Bengaluru_Project_Guide.md"),
        ("results/tables/phase5_notes.md", "documentation/phase5_notes.md"),
    ]:
        if _copy(source, dest):
            included.append(dest)
    for figure in sorted((ROOT / "reports/figures").glob("*.png")):
        dest = RELEASE / "figures" / figure.name
        dest.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(figure, dest)
        included.append(dest.relative_to(RELEASE).as_posix())

    dataset_readme = """# HeatScape Bengaluru derived data release

## Scope and interpretation

This package contains derived outputs for the 1995, 2005, 2015, and 2025 Bengaluru analysis. Tabular summaries and cell/ward GeoPackages use the methods and caveats in the included report. The project grid is 500 m, clipped to the 2025 GBA ward union. Projected vector products use EPSG:32643 unless noted in the GeoPackage metadata. LST values are degrees Celsius and represent Landsat land-surface skin temperature, not air temperature. Class areas and transitions are provisional GHSL / NDVI / MNDWI proxy outputs; independent LULC accuracy assessment was not conducted.

The original 30 m Landsat, LULC, DEM, slope, and UTFVI rasters remain in Google Earth Engine and are not redistributed here. No raw OSM roads/parks/water geometries are included. Some derived grid attributes, including road density and proximity, were calculated from OpenStreetMap contributors' data. © OpenStreetMap contributors; OSM is available under the Open Database License (ODbL). Attribution and licensing requirements apply to those derived OSM fields. The remaining project-created summaries are released under CC BY 4.0 to the extent the source terms allow; source dataset terms continue to apply.

## Files

- `tables/`: class areas/transitions, LST and correlations, MODIS comparison, hotspot summaries, model summaries, ward HVI ranking, original and ML-based 2035 scenario/back-test tables, database timings, and 500 m cell-year feature table.
- `vectors/`: 500 m cell grid with annual attributes and Gi* fields, chronic hotspot result (empty under the strict all-epoch definition), ward HVI layer, back-test cells, and original and ML-based scenario cells.
- `training_points/`: 2025 auto-training sample created from stable WorldCover/Dynamic World pixels. It is a training sample, not independent validation data.
- `figures/`: generated project figures.
- `documentation/`: final report and claim-to-evidence register.
- `rasters/`: intentionally empty; raster assets remain in Earth Engine.

## Class codes

1 built-up; 2 tree/dense vegetation; 3 cropland/grass/shrub (named `vegetation` in the grid table); 4 water; 5 barren/open. Do not treat the code values as accuracy-validated classes.

## Reproduction and citation

Analysis scripts and instructions are in the GitHub project repository. Start with its README and `IMPLEMENTATION_PLAN.md`. Cite as “HeatScape Bengaluru student project team (2026), HeatScape Bengaluru derived data release, version 1.0.0”; replace with the Zenodo DOI citation after the owner publishes the deposit. The DOI is not yet assigned.

## Known limitations

Manual LULC labels and independent accuracy assessment were skipped for the deadline. SUHI values under the selected reference ring are negative and anomalous. HVI is a relative screening index without health-outcome validation. The ML-based 2035 output is an illustrative land-cover what-if using proxy transitions and a 2025 cross-sectional LST model; its historical growth-location back-test is weak, and it is not a physical forecast. The OSM building layer was omitted due laptop memory limits.
"""
    (RELEASE / "README_dataset.md").write_text(dataset_readme)
    included.append("README_dataset.md")
    (RELEASE / "LICENSE_CC-BY-4.0.txt").write_text(
        "Creative Commons Attribution 4.0 International (CC BY 4.0) applies to the project-created materials in this release to the extent permitted by their source licenses. "
        "It does not replace any upstream dataset terms. OpenStreetMap-derived information remains subject to ODbL attribution and share-alike terms where applicable. "
        "License text: https://creativecommons.org/licenses/by/4.0/legalcode\n"
    )
    included.append("LICENSE_CC-BY-4.0.txt")

    metadata = {
        "title": "HeatScape Bengaluru: Derived Urban Land-Cover and Surface-Heat Outputs, 1995–2025",
        "upload_type": "dataset",
        "description": "Derived 500 m grid, ward screening, land-cover proxy summaries, Landsat surface-temperature summaries, spatial statistics, model results, scenario outputs, figures, and report for the HeatScape Bengaluru student project. Manual LULC reference labels and independent accuracy assessment were not completed; class-dependent outputs are provisional proxies. LST is surface skin temperature, HVI is relative, and the ML-based 2035 land-cover what-if is not a physical forecast; its historical growth-location back-test is weak.",
        "creators": [{"name": "HeatScape Bengaluru student project team", "affiliation": "Add team institution and authors before Zenodo publication"}],
        "keywords": ["Bengaluru", "urban heat", "land surface temperature", "land-cover change", "Google Earth Engine", "PostGIS", "spatial analysis"],
        "license": "CC-BY-4.0",
        "version": "1.0.0",
        "publication_date": "2026-12-04",
        "related_identifiers": [],
        "notes": "Zenodo DOI pending owner publication. OSM-derived fields retain ODbL obligations; see README_dataset.md."
    }
    (RELEASE / "metadata.json").write_text(json.dumps(metadata, indent=2) + "\n")
    included.append("metadata.json")

    checksums = []
    for relative in sorted(set(included)):
        digest = hashlib.sha256((RELEASE / relative).read_bytes()).hexdigest()
        checksums.append(f"{digest}  {relative}")
    (RELEASE / "CHECKSUMS.sha256").write_text("\n".join(checksums) + "\n")
    archive = RELEASE / "HeatScape_Bengaluru_v1.0.0.zip"
    with zipfile.ZipFile(archive, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=6) as package:
        for relative in sorted(set(included) | {"CHECKSUMS.sha256"}):
            package.write(RELEASE / relative, arcname=relative)
    archive_hash = hashlib.sha256(archive.read_bytes()).hexdigest()
    archive.with_suffix(archive.suffix + ".sha256").write_text(
        f"{archive_hash}  {archive.name}\n"
    )
    total_bytes = sum((RELEASE / rel).stat().st_size for rel in set(included))
    print(f"Built release package with {len(set(included))} payload files ({total_bytes / 1e6:.1f} MB).")
    print(f"Created Zenodo-ready archive {archive.relative_to(ROOT)} ({archive.stat().st_size / 1e6:.1f} MB).")
    print("No original raster imagery or raw OSM geometries are included; see release/README_dataset.md.")
    print("Zenodo upload/publication and named creator details remain owner actions.")


if __name__ == "__main__":
    main()
