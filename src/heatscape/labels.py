"""Validation, spatial blocking and splitting for Phase 2 reference points."""

from __future__ import annotations

from collections.abc import Iterable

import numpy as np
import pandas as pd
from pyproj import Transformer

POINT_COLUMNS = (
    "id",
    "year",
    "class",
    "lon",
    "lat",
    "split",
    "source",
    "annotator",
    "verified_years",
)
REQUIRED_POINT_COLUMNS = ("id", "year", "class", "lon", "lat", "source", "annotator")
WORLD_COVER_TO_CLASS = {50: 1, 10: 2, 95: 2, 20: 3, 30: 3, 40: 3, 80: 4, 90: 4, 60: 5, 100: 5}
DYNAMIC_WORLD_TO_CLASS = {6: 1, 1: 2, 2: 3, 4: 3, 5: 3, 3: 3, 0: 4, 7: 5}


def validate_points(
    points: pd.DataFrame,
    *,
    year: int,
    class_codes: Iterable[int],
) -> pd.DataFrame:
    """Validate and normalize one point CSV without changing its labels."""
    missing = sorted(set(REQUIRED_POINT_COLUMNS) - set(points.columns))
    if missing:
        raise ValueError(f"Point file for {year} is missing columns: {', '.join(missing)}")

    frame = points.copy()
    if "split" not in frame:
        frame["split"] = ""
    if "verified_years" not in frame:
        frame["verified_years"] = ""
    frame = frame.loc[:, [*POINT_COLUMNS, *[c for c in frame.columns if c not in POINT_COLUMNS]]]
    frame["id"] = frame["id"].astype("string").str.strip()
    if frame["id"].isna().any() or frame["id"].eq("").any():
        raise ValueError(f"Point IDs must be non-empty for {year}")
    if frame["id"].duplicated().any():
        dupes = frame.loc[frame["id"].duplicated(), "id"].head(5).tolist()
        raise ValueError(f"Duplicate point IDs for {year}: {dupes}")

    for column in ("year", "class"):
        frame[column] = pd.to_numeric(frame[column], errors="raise").astype(int)
    frame["lon"] = pd.to_numeric(frame["lon"], errors="raise")
    frame["lat"] = pd.to_numeric(frame["lat"], errors="raise")
    if not frame["year"].eq(year).all():
        raise ValueError(f"Every point in this file must have year={year}")
    invalid = sorted(set(frame["class"]) - set(class_codes))
    if invalid:
        raise ValueError(f"Invalid class code(s) for {year}: {invalid}")
    if (~frame["lon"].between(-180, 180)).any() or (~frame["lat"].between(-90, 90)).any():
        raise ValueError(f"Coordinates must be longitude/latitude in EPSG:4326 for {year}")
    if frame[["lon", "lat", "class"]].isna().any().any():
        raise ValueError(f"Point coordinates and classes cannot be blank for {year}")

    for column in ("source", "annotator"):
        frame[column] = frame[column].fillna("").astype(str).str.strip()
        if frame[column].eq("").any():
            raise ValueError(f"Every point must have a non-empty {column} for {year}")
    frame["split"] = frame["split"].fillna("").astype(str).str.strip().str.lower()
    frame["verified_years"] = frame["verified_years"].fillna("").astype(str).str.strip()
    return frame.reset_index(drop=True)


def assign_blocks(
    points: pd.DataFrame,
    *,
    block_size_m: int,
    analysis_crs: str = "EPSG:32643",
) -> pd.DataFrame:
    """Project lon/lat points and assign stable metre-based spatial blocks."""
    if block_size_m <= 0:
        raise ValueError("block_size_m must be positive")
    transformer = Transformer.from_crs("EPSG:4326", analysis_crs, always_xy=True)
    x, y = transformer.transform(points["lon"].to_numpy(), points["lat"].to_numpy())
    frame = points.copy()
    frame["utm_x"] = x
    frame["utm_y"] = y
    bx = np.floor(frame["utm_x"].to_numpy() / block_size_m).astype("int64")
    by = np.floor(frame["utm_y"].to_numpy() / block_size_m).astype("int64")
    frame["block"] = pd.Series(bx, index=frame.index).astype(str) + "_" + pd.Series(
        by, index=frame.index
    ).astype(str)
    return frame


def split_manual_points_by_block(
    points: pd.DataFrame,
    *,
    train_fraction: float,
    seed: int,
    min_train_per_class: int,
    min_validation_per_class: int,
    max_attempts: int = 500,
) -> pd.DataFrame:
    """Find a seeded whole-block split with adequate class counts."""
    if not 0 < train_fraction < 1:
        raise ValueError("train_fraction must be between 0 and 1")
    if points["block"].nunique() < 2:
        raise ValueError("At least two distinct spatial blocks are required for a split")

    class_codes = sorted(points["class"].unique())
    target_train = len(points) * train_fraction
    best: tuple[float, pd.DataFrame] | None = None
    block_sizes = points.groupby("block", sort=False).size().to_dict()
    blocks = np.array(list(block_sizes), dtype=object)

    for attempt in range(max_attempts):
        rng = np.random.default_rng(seed + attempt)
        order = rng.permutation(blocks)
        selected: set[str] = set()
        count = 0
        for block in order:
            if count >= target_train and selected:
                break
            selected.add(str(block))
            count += block_sizes[block]

        split = points.copy()
        split["split"] = np.where(split["block"].isin(selected), "train", "val")
        train = split[split["split"].eq("train")]
        validation = split[split["split"].eq("val")]
        train_counts = train["class"].value_counts().reindex(class_codes, fill_value=0)
        val_counts = validation["class"].value_counts().reindex(class_codes, fill_value=0)
        valid = (
            train_counts.ge(min_train_per_class).all()
            and val_counts.ge(min_validation_per_class).all()
        )
        score = abs(len(train) - target_train)
        if valid and (best is None or score < best[0]):
            best = (score, split)
            if score == 0:
                break

    if best is None:
        totals = points["class"].value_counts().sort_index().to_dict()
        raise ValueError(
            "Could not form spatially disjoint train/validation splits with the required "
            f"class counts after {max_attempts} seeds. Total points by class: {totals}. "
            "Add points in underrepresented classes and spread them across more 5 km blocks."
        )

    result = best[1]
    train_blocks = set(result.loc[result["split"].eq("train"), "block"])
    val_blocks = set(result.loc[result["split"].eq("val"), "block"])
    if train_blocks.intersection(val_blocks):
        raise AssertionError("Spatial leakage: a block appears in both splits")
    return result


def prepare_2025_split(
    auto_train: pd.DataFrame,
    manual_validation: pd.DataFrame,
    *,
    block_size_m: int,
    analysis_crs: str,
    min_train_per_class: int,
    min_validation_per_class: int,
) -> pd.DataFrame:
    """Keep 2025 manual validation independent of auto-labelled training blocks."""
    train = assign_blocks(auto_train, block_size_m=block_size_m, analysis_crs=analysis_crs)
    validation = assign_blocks(
        manual_validation, block_size_m=block_size_m, analysis_crs=analysis_crs
    )
    validation_blocks = set(validation["block"])
    train = train.loc[~train["block"].isin(validation_blocks)].copy()
    class_codes = sorted(set(auto_train["class"]) | set(manual_validation["class"]))
    train_counts = train["class"].value_counts().reindex(class_codes, fill_value=0)
    validation_counts = validation["class"].value_counts().reindex(class_codes, fill_value=0)
    too_small = {
        code: (int(train_counts[code]), int(validation_counts[code]))
        for code in class_codes
        if train_counts[code] < min_train_per_class
        or validation_counts[code] < min_validation_per_class
    }
    if too_small:
        raise ValueError(
            "2025 manual validation blocks overlap too many auto-training blocks or "
            f"class counts are insufficient. (train, validation) by class: {too_small}. "
            "Spread manual validation points into separate 5 km blocks."
        )
    train["split"] = "train"
    validation["split"] = "val"
    combined = pd.concat([train, validation], ignore_index=True)
    if set(train["block"]).intersection(validation_blocks):
        raise AssertionError("2025 train and manual-validation blocks overlap")
    return combined
