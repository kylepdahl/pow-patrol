# Pow Patrol (commercial-ready build)

Free 15-day snow forecasts built only from commercially usable data:
NOAA NBM + GFS (public domain), fetched straight from NOAA's open AWS buckets.
No Open-Meteo, OpenSnow, resort or SNOTEL data.

- `build_forecast.py` downloads the needed GRIB fields and writes `forecast.json` (+ `analysis.json` cache of past-day estimates).
- `index.html` is the static site; `about/terms/privacy.html` are drafts to have reviewed.
- `.github/workflows/forecast.yml` rebuilds and deploys 4x/day.

Before launch: replace `kylepdahl@gmail.com`, get the legal pages reviewed, pick a custom domain and a host that permits
commercial use, then add the ad network script inside `enableAds()` in index.html (only runs after consent).
Run locally: `python3 -m venv .venv && .venv/bin/pip install -r requirements.txt && .venv/bin/python build_forecast.py`.
