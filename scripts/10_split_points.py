"""Validate reference labels and make leakage-safe spatial train/validation splits."""

from __future__ import annotations

import argparse

import pandas as pd

from heatscape.config import ROOT, load_config
from heatscape.labels import (
    POINT_COLUMNS,
    assign_blocks,
    prepare_2025_split,
    split_manual_points_by_block,
    validate_points,
)
from heatscape.metrics import log_metric


def _read(path, year: int, classes: list[int]) -> pd.DataFrame:
    if not path.is_file():
        raise FileNotFoundError(
            f"Missing Phase 2 labels: {path.relative_to(ROOT)}. See "
            "data/training_points/PROTOCOL.md. Digitize the points before splitting."
        )
    return validate_points(pd.read_csv(path), year=year, class_codes=classes)


def _require_counts(frame: pd.DataFrame, classes: list[int], minimum: int, label: str) -> None:
    counts = frame["class"].value_counts().reindex(classes, fill_value=0)
    low = {code: int(counts[code]) for code in classes if counts[code] < minimum}
    if low:
        raise ValueError(
            f"{label} needs at least {minimum} points per class; current counts: "
            f"{counts.to_dict()}. See data/training_points/PROTOCOL.md."
        )


def _split_one(year: int, cfg: dict) -> None:
    classes = sorted(int(code) for code in cfg["lulc"]["classes"])
    points_dir = ROOT / "data" / "training_points"
    block_size = int(cfg["lulc"]["block_size_m"])
    min_train = int(cfg["lulc"]["min_points_per_class"])
    min_validation = int(cfg["lulc"].get("min_validation_points_per_class", 20))

    if year == 2025:
        auto_path = points_dir / "points_2025_train_auto.csv"
        validation_path = points_dir / "points_2025_validation.csv"
        auto = _read(auto_path, year, classes)
        validation = _read(validation_path, year, classes)
        if not validation["source"].str.lower().str.startswith("manual").all():
            raise ValueError("2025 validation labels must be manual, independent interpretations")
        _require_counts(auto, classes, min_train, "2025 auto training labels")
        _require_counts(validation, classes, 50, "2025 manual validation labels")
        result = prepare_2025_split(
            auto,
            validation,
            block_size_m=block_size,
            analysis_crs=cfg["crs"]["analysis"],
            min_train_per_class=min_train,
            min_validation_per_class=50,
        )
        dropped = len(auto) - int(result["split"].eq("train").sum())
        log_metric("points.2025.auto_dropped_for_block_overlap", dropped, "Auto points in manual-validation blocks")
    else:
        manual = _read(points_dir / f"points_{year}.csv", year, classes)
        _require_counts(manual, classes, min_train + min_validation, f"{year} manual labels")
        blocked = assign_blocks(
            manual,
            block_size_m=block_size,
            analysis_crs=cfg["crs"]["analysis"],
        )
        result = split_manual_points_by_block(
            blocked,
            train_fraction=float(cfg["lulc"]["train_fraction"]),
            seed=int(cfg["seed"]),
            min_train_per_class=min_train,
            min_validation_per_class=min_validation,
        )

    output = points_dir / f"points_{year}_split.csv"
    columns = [*POINT_COLUMNS, "block", "utm_x", "utm_y"]
    result.loc[:, columns].sort_values(["split", "class", "id"]).to_csv(output, index=False)
    for split in ("train", "val"):
        counts = result.loc[result["split"].eq(split), "class"].value_counts()
        total = int(result["split"].eq(split).sum())
        log_metric(f"n_{split}.{year}", total, f"Spatially disjoint {split} points")
        for class_code in classes:
            count = int(counts.get(class_code, 0))
            class_name = cfg["lulc"]["classes"][class_code]
            log_metric(f"n_{split}.{year}.{class_code}", count, f"Class {class_name}")
            print(f"{year} {split}: class {class_code} ({class_name}) = {count}")

    train_blocks = set(result.loc[result["split"].eq("train"), "block"])
    validation_blocks = set(result.loc[result["split"].eq("val"), "block"])
    if train_blocks.intersection(validation_blocks):
        raise AssertionError(f"Spatial leakage in {year}: a 5 km block occurs in both splits")
    print(f"Wrote {len(result)} points to {output.relative_to(ROOT)}; blocks are disjoint.")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--year", type=int, action="append", help="Process only this year; repeatable")
    args = parser.parse_args()
    cfg = load_config()
    years = sorted(args.year or [int(year) for year in cfg["epochs"]])
    unknown = sorted(set(years) - {int(year) for year in cfg["epochs"]})
    if unknown:
        parser.error(f"Unknown epoch(s): {unknown}")
    for year in years:
        _split_one(year, cfg)


if __name__ == "__main__":
    main()
