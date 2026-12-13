# Working on Pow Patrol (the commercial site)

Free 15-day snow forecasts for any US/Canada ski area and SNOTEL station. Meant to be published, eventually with ads.
Live at https://kylepdahl.github.io/pow-patrol/ (GitHub Pages), repo `kylepdahl/pow-patrol`.
**This is the repo to work in. The separate hobby site (`opensource-snow`) is off limits: don't read from it, copy from it, or edit it.**

**What we're building and in what order: see `ROADMAP.md`.** Read it before starting new work.

## The one big rule: only commercially usable data
Because the site will carry ads, every data source must allow commercial use. Allowed:
- NOAA NBM, GFS (public domain), ECMWF open data (CC BY 4.0, keep the attribution), NRCS SNOTEL (public domain), OpenStreetMap (ODbL, attribute), Natural Earth (public domain), AWS Terrarium elevation tiles.

**Never add or copy:** OpenSnow numbers, resort-reported snowfall, Open-Meteo (its free tier is non-commercial), scraped data from other forecast sites, or anyone's logos. Check a source's license before adding it, and say which one in the code comment.

## How it works
- `build_forecast.py` downloads only the needed GRIB fields (byte ranges from each file's `.idx`), reads the grid point nearest each place, and writes `forecast.json`: `{updated, nbm_cycle, gfs_cycle, dates[31], p:{id:[tenths of inches]}, m:{id:{d,g}}}`. NBM's own snowfall (weight 3) is blended with ECMWF (weight 1, liquid scaled to NBM); GFS is the fallback and fills past days; days 11+ without NBM are halved (`LONG_RANGE`); an elevation adjustment applies to NBM only. Past days are cached in `analysis.json` (committed by the workflow; bump `ANALYSIS_VERSION` when the way values are read changes, so the cache is rebuilt). NBM GRIB uses alternative row scanning (every second row stored east-to-west); `Grid.read` flips those rows, because eccodes returns latitudes and longitudes in plain order. A full rebuild without the cache takes about 5 minutes.
- `build_forecast.py` also writes `weather.json` (not committed): `{updated, dates[16], keys, p:{id:[high_f[], low_f[], wind_mph[], gust_mph[], snow_level_100ft[], snow_ratio[]]}}` per forecast day. Display only, it never changes snow numbers. Gust, snow level and ratio are NBM fields (`GUST`, `SNOWLVL`, `SNOWLR`); if one fails to download the snow fields still go through. The home page loads it only when someone opens "Daily weather"; resort pages embed it.
- `snotel_history.py` writes `snotel.json` (not committed, build-time only): season-to-date daily snow depth and snow water equivalent for every SNOTEL station since Oct 1, plus the NRCS median SWE for the newest day. `build_pages.py` uses it for the "Measured snow nearby" card (up to 3 stations within 25 miles). A failure writes no stations and the card is left out.
- Snow map: `build_forecast.py` adds up NBM's full-grid 6-hour ASNOW and writes `snowmap-24.webp`, `snowmap-72.webp` and `snowmap-120.webp` (resampled onto web mercator over `MAP_BOUNDS`, smooth colour ramp, clear under 0.5", faint stripes outside NOAA's grid) plus `snowmap.json` (run, bounds, windows, colour stops), all build-time only. `build_pages.py` makes `map.html`; `map.js` draws it with MapLibre GL JS 5.24.1 (vendored in `vendor/maplibre/`, BSD-3-Clause, keep its LICENSE.txt). Everything the map loads is served from this site, so no third-party requests (adding an outside tile or font host means a privacy-page change, so a PR). Committed inputs: `tiles/hs/{z}/{x}/{y}.webp` (zoom 3-7 shaded terrain from AWS Terrain Tiles, `tools/make_hillshade_tiles.py`; its required USGS/NOAA/Canada/INEGI credit is on the map page and about page; update `HS_BOUNDS` in build_pages.py if you remake them), `map_geo.json` (land, state/province/country lines, state names and towns from Natural Earth, public domain, `tools/make_map_geo.py`) and `fonts/` (Noto Sans glyphs, SIL OFL 1.1, `fonts/OFL.txt`). Rebuild those by hand only. If the snowfall pictures fail, the map page is left out and nothing else breaks.
- `log_forecast.py` runs after `build_forecast.py` and saves the first forecast of each America/Denver day as `log/YYYY-MM-DD.json.gz` (committed by the workflow, about 30 KB a day): `{updated, nbm_cycle, gfs_cycle, dates[7], p:{id:[tenths for 7 days]}, ranges:{qmd_cycle, windows, p}}`. It is the record we will score accuracy from; never edit or delete old files, and never show an accuracy number that isn't computed from them against measured data.
- `build_forecast.py` also writes `ranges.json` (not committed): `{updated, qmd_cycle, windows:[{start,end}], p:{id:[[low,likely,high] tenths per window] or null}}`. Two 3-day windows from the newest 00z/12z NBM probabilistic (qmd) run. The likely number is our own blended forecast for that window; low and high scale it by NBM's 10th/50th and 90th/50th precipitation percentiles (when the 50th is under 1 mm, low is 0 and high uses our snow ratio on the 90th). Resort pages show a "How much could fall" card; home cards show the first window.
- `build_forecast.py` also writes `hourly/<id>.json` (not committed) for places the NBM covers: about 3 days in steps (hourly to 48 h, then 3-hourly). Snow per step is the blended 6-hour snow spread by NBM precipitation timing, so it adds up to the daily totals. `chart.js` draws it (SVG, no libraries) on resort pages and in home cards.
- `build_places.py` makes `places.json` (about 560 ski areas from OSM, 919 SNOTEL stations, a few backcountry zones). Run it rarely: `python build_places.py fetch` then `build`.
- `build_pages.py` writes one crawlable page per ski area and state, plus `sitemap.xml` and `robots.txt`, into `site/`.
- `index.html` is the app: search, favorites (localStorage keys `fav`, `sort`, `consent`), cookie consent, `enableAds()` stub. `about/terms/privacy.html` are drafts that need legal review before launch.
- `.github/workflows/forecast.yml` rebuilds and deploys four times a day. It also deploys to Cloudflare Pages if the secrets `CLOUDFLARE_API_TOKEN` / `CLOUDFLARE_ACCOUNT_ID` exist (they don't yet). `SITE_URL` sets the canonical address.

## Run it locally
```bash
python3 -m venv .venv && .venv/bin/pip install -r requirements.txt
.venv/bin/python build_forecast.py     # needs internet and eccodes; takes a few minutes
mkdir -p site && .venv/bin/python build_pages.py && cp about.html terms.html privacy.html forecast.json weather.json ranges.json places.json chart.js logo.svg icon.png og-image.png site/ && cp -r hourly site/
python3 -m http.server 8000 --directory site
```

## Rules to keep
1. `git pull --rebase` before pushing. The workflow commits `analysis.json`.
2. Ads: nothing ad- or analytics-related may load before the visitor accepts cookies. Ad network code goes only inside `enableAds()`. `?ads=preview` shows empty ad slots.
3. Snowfall estimates are not avalanche forecasts; keep that wording wherever backcountry spots appear.
4. The contact address in the legal pages is the owner's; leave it unless told to change it.
5. No secrets in the repo.

## Gotchas
- NBM longitudes arrive as 0–360; they're wrapped in the code.
- NRCS SNOTEL sometimes answers slowly or with 504; the build gives up fast and keeps going.
- AWS's ECMWF bucket throttles; use `data.ecmwf.int`.
- Ideas not built yet: NBM snow level/ratio fields to improve days 6–10 at Brighton, Deer Valley and Snowbasin; logging forecasts so accuracy can be scored; a custom domain.
- On macOS use `sed -i ''` or edit with a script.

## Layout check
Run `node tools/ui_check.js http://localhost:8765/ /tmp/ui` against a local copy of site/ before pushing any change to how pages look, and fix everything it reports. It covers 6 widths in light and dark mode.
