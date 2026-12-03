"""Post-run checks for Phase 3 result tables."""

from __future__ import annotations

import csv
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
TABLES = ROOT / "results" / "tables"
EPOCHS = {1995, 2005, 2015, 2025}


def _rows(filename: str) -> list[dict[str, str]]:
    path = TABLES / filename
    assert path.is_file(), f"Missing Phase 3 output: {path.relative_to(ROOT)}; run make phase3 first"
    with path.open(newline="", encoding="utf-8") as stream:
        return list(csv.DictReader(stream))


def test_lst_summary_has_four_plausible_epochs() -> None:
    rows = _rows("lst_summary.csv")
    assert {int(row["year"]) for row in rows} == EPOCHS
    assert len(rows) == 4
    for row in rows:
        p5, mean, p95 = (float(row[key]) for key in ("p5_c", "mean_c", "p95_c"))
        assert 0 <= p5 <= mean <= p95 <= 70, f"Implausible LST percentiles for {row['year']}"


def test_suhi_is_reported_for_each_epoch_and_marked_proxy() -> None:
    rows = _rows("suhi.csv")
    assert {int(row["year"]) for row in rows} == EPOCHS
    assert len(rows) == 4
    for row in rows:
        assert float(row["n_urban"]) > 0
        assert float(row["n_reference"]) > 0
        assert "provisional" in row["lulc_source"].lower()


def test_utfvi_level_areas_exist_for_all_epochs() -> None:
    rows = _rows("utfvi_class_area.csv")
    assert len(rows) == 24
    for year in EPOCHS:
        year_rows = [row for row in rows if int(row["year"]) == year]
        assert {int(row["level"]) for row in year_rows} == set(range(6))
        assert sum(float(row["area_km2"]) for row in year_rows) > 0


def test_correlations_have_expected_pairs_and_valid_coefficients() -> None:
    rows = _rows("correlations.csv")
    expected_pairs = {"lst_ndvi", "lst_ndbi", "lst_mndwi"}
    assert len(rows) == 12
    assert {int(row["year"]) for row in rows} == EPOCHS
    assert {row["pair"] for row in rows} == expected_pairs
    for row in rows:
        assert int(row["n"]) >= 2
        assert -1 <= float(row["pearson_r"]) <= 1
        assert -1 <= float(row["spearman_rho"]) <= 1


def test_modis_crosscheck_has_three_supported_epochs() -> None:
    rows = _rows("modis_check.csv")
    assert {int(row["year"]) for row in rows} == {2005, 2015, 2025}
    assert len(rows) == 3
    for row in rows:
        assert int(row["n_cells"]) >= 3
        assert -1 <= float(row["pearson_r"]) <= 1
        assert float(row["rmse_c"]) >= 0


@pytest.mark.parametrize("year", sorted(EPOCHS))
def test_correlation_sample_exists(year: int) -> None:
    path = TABLES / f"corr_sample_{year}.csv"
    assert path.is_file(), f"Missing correlation sample {path.relative_to(ROOT)}"
