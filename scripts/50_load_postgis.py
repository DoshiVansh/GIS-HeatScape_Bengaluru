"""Load the Phase 4 products and OSM vectors into the local PostGIS database."""

from __future__ import annotations

import argparse

from sqlalchemy.exc import OperationalError

from heatscape.db import load_project_tables, make_engine


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--chunk-size", type=int, default=5000,
                        help="Maximum vector features held in RAM per read (default: 5000)")
    args = parser.parse_args()
    if args.chunk_size < 100:
        parser.error("--chunk-size must be at least 100")
    engine = make_engine()
    try:
        with engine.connect() as connection:
            connection.exec_driver_sql("SELECT 1")
        load_project_tables(engine, chunk_size=args.chunk_size)
    except OperationalError as error:
        raise SystemExit(
            "Cannot connect to PostGIS. Start the database with `docker compose up -d --wait db`, "
            "check `.env` PG_PASSWORD/PG_HOST/PG_PORT, then rerun this script."
        ) from error
    finally:
        engine.dispose()


if __name__ == "__main__":
    main()
