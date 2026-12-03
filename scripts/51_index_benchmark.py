"""Compare spatial query plans before and after GiST indexes are installed."""

from __future__ import annotations

import json
import re
import statistics
from pathlib import Path

import pandas as pd
from sqlalchemy import text

from heatscape.config import ROOT
from heatscape.db import execute_sql_file, make_engine
from heatscape.metrics import log_metric


def _queries(path: Path) -> dict[str, str]:
    lines = path.read_text(encoding="utf-8").splitlines()
    result = {}
    i = 0
    while i < len(lines):
        match = re.fullmatch(r"-- Q([1-4])", lines[i].strip())
        if not match:
            i += 1
            continue
        query_id = f"Q{match.group(1)}"
        i += 1
        chunks = []
        while i < len(lines):
            line = lines[i]
            i += 1
            chunks.append(line)
            if ";" in line:
                break
        query = "\n".join(chunks).strip().rstrip(";").strip()
        if query:
            result[query_id] = query
    if set(result) != {"Q1", "Q2", "Q3", "Q4"}:
        raise ValueError(f"Expected Q1–Q4 in {path}; found {sorted(result)}")
    return result


def _plan(connection, query: str) -> dict:
    payload = connection.execute(text("EXPLAIN (ANALYZE, BUFFERS, FORMAT JSON) " + query)).scalar_one()
    plan = payload[0]["Plan"] if isinstance(payload, list) else json.loads(payload)[0]["Plan"]
    return {
        "median_ms": float(payload[0]["Execution Time"] if isinstance(payload, list)
                            else json.loads(payload)[0]["Execution Time"]),
        "root_node": plan.get("Node Type", "unknown"),
        "rows": int(plan.get("Actual Rows", 0)),
    }


def _measure(engine, query_id: str, query: str, indexed: bool, repeats: int = 5) -> dict:
    observations = []
    with engine.connect() as connection:
        for _ in range(repeats):
            observations.append(_plan(connection, query))
    kept = observations[1:]  # discard the first warm-up execution
    return {
        "query_id": query_id,
        "indexed": indexed,
        "median_ms": statistics.median(item["median_ms"] for item in kept),
        "plan_root_node": kept[-1]["root_node"],
        "rows": kept[-1]["rows"],
        "repeats": repeats,
        "warmup_discarded": True,
    }


def main() -> None:
    engine = make_engine()
    queries = _queries(ROOT / "sql/queries.sql")
    with engine.begin() as connection:
        connection.execute(text("DROP INDEX IF EXISTS idx_wards_geom_utm"))
        connection.execute(text("DROP INDEX IF EXISTS idx_wards_geom"))
        connection.execute(text("DROP INDEX IF EXISTS idx_grid_geom_utm"))
        connection.execute(text("DROP INDEX IF EXISTS idx_grid_geom"))
        connection.execute(text("DROP INDEX IF EXISTS idx_grid_centroid_utm"))
        connection.execute(text("DROP INDEX IF EXISTS idx_parks_geom_utm"))
        connection.execute(text("DROP INDEX IF EXISTS idx_parks_geom"))
        connection.execute(text("DROP INDEX IF EXISTS idx_water_geom_utm"))
        connection.execute(text("DROP INDEX IF EXISTS idx_roads_geom_utm"))
        connection.execute(text("DROP INDEX IF EXISTS idx_chronic_centroid_utm"))
    rows = []
    for indexed in (False, True):
        if indexed:
            execute_sql_file(engine, ROOT / "sql/indexes.sql")
            with engine.begin() as connection:
                connection.execute(text("ANALYZE"))
        for query_id, query in queries.items():
            row = _measure(engine, query_id, query, indexed)
            rows.append(row)
            print(f"{query_id} indexed={indexed}: {row['median_ms']:.3f} ms "
                  f"({row['plan_root_node']}, rows={row['rows']})")
    frame = pd.DataFrame(rows)
    out = ROOT / "results/tables/db_timing.csv"
    out.parent.mkdir(parents=True, exist_ok=True)
    frame.to_csv(out, index=False)
    for query_id in ("Q1", "Q2", "Q4"):
        pair = frame.loc[frame["query_id"] == query_id].set_index("indexed")
        noindex, indexed = float(pair.loc[False, "median_ms"]), float(pair.loc[True, "median_ms"])
        log_metric(f"db.{query_id.lower()}_ms_noindex", noindex,
                   "Median of four EXPLAIN ANALYZE runs after warm-up")
        log_metric(f"db.{query_id.lower()}_ms_index", indexed,
                   "Median of four EXPLAIN ANALYZE runs after warm-up")
        log_metric(f"db.speedup_{query_id.lower()}", noindex / indexed if indexed > 0 else None,
                   "Observed local ratio; small project scale, not a general speed claim")
    with engine.connect() as connection:
        greening = pd.read_sql_query(text(queries["Q2"]), connection)
    greening_path = ROOT / "results/tables/greening_priority.csv"
    greening.to_csv(greening_path, index=False)
    print(f"Wrote {out} and {greening_path}; Q2 candidates={len(greening)}")
    engine.dispose()


if __name__ == "__main__":
    main()
