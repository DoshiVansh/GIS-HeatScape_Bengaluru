"""Verify a local PostGIS database connection."""

import os

from dotenv import load_dotenv
from sqlalchemy import URL, create_engine, text


def main() -> None:
    load_dotenv()
    password = os.environ.get("PG_PASSWORD", "heatscape_dev")
    url = URL.create(
        "postgresql+psycopg2",
        username="heatscape",
        password=password,
        host="localhost",
        port=5432,
        database="heatscape",
    )
    with create_engine(url).connect() as connection:
        version = connection.execute(text("SELECT PostGIS_Version();")).scalar_one()
    print(f"PostGIS connection OK: {version}")


if __name__ == "__main__":
    main()
