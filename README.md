# HeatScape Bengaluru

An open, reproducible study of Bengaluru's land-cover change and land-surface heat from satellite data. The project will map four epochs (1995, 2005, 2015, 2025), examine heat patterns and vegetation relationships, estimate ward-level heat vulnerability, and build a decision-support dashboard.

## Project scope

- Study area: Bengaluru ward union plus an 8 km analysis buffer.
- Epochs: 1995, 2005, 2015, 2025; dry-season composites (January–April).
- Land-cover classes: built-up, tree/dense vegetation, cropland/grass/shrub, water, barren/open.
- Analysis grid: 500 m; ward polygons are the decision unit (1 km grid fallback).
- Dashboard MVP: Google Earth Engine App.

These are planned methods and outputs; results will be reported only after analysis and validation.

## Setup

Create the Conda environment from the repository root:

```bash
conda env create -f environment.yml
conda activate heatscape
python -m pip install -e . --no-deps
```

Copy `.env.example` to `.env` and set `GEE_PROJECT` to your registered Earth Engine Cloud project ID. Never commit `.env` or credentials.

Authenticate Earth Engine once, then run the access smoke test:

```bash
earthengine authenticate
python scripts/00_smoke_gee.py
```

Start PostGIS and run its connection check:

```bash
docker compose up -d db
python scripts/00_smoke_postgis.py
```

Run the Phase 0 checks with `make check PHASE=0`. See [IMPLEMENTATION_PLAN.md](IMPLEMENTATION_PLAN.md) for the phase gates and methods.
