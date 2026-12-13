# Pow Patrol roadmap: a legit alternative to OpenSnow

Goal: a free, fast, trustworthy snow forecast site and app with the same kinds of features as OpenSnow, or better, built on our own work and on data we're allowed to use commercially.

## How to compete legitimately (read first)
- **Build the same *kinds* of features, never the same stuff.** Don't copy OpenSnow's code, text, design assets, brand, logos, layout details that are distinctive, forecaster writing, photos or data. Similar categories (forecasts, maps, alerts) are fine; look-alike branding is not. Pow Patrol needs its own name, look and voice.
- **Data comes only from sources that allow commercial use** (see AGENTS.md). No scraping of OpenSnow or other forecast sites. If a feature needs licensed data (resort lift status, webcam feeds, resort-reported snowfall), either link out to the resort or skip it until there's a written agreement.
- **Don't fake it.** No invented reviews, forecasters, testimonials or accuracy claims. Any accuracy number shown must come from our own scoring against measured data.
- **Be honest about uncertainty.** Say when the models disagree. This is where we can be better than the incumbents.

## Where we're ahead or can get ahead
1. **Show our accuracy.** Log every forecast, score it against SNOTEL snow depth, publish a public "how accurate are we" page. Nobody else does this well. (Needs: forecast logging, a scorer, a page.)
2. **Show the range, not one number.** ECMWF ensemble open data (51 members) and NBM percentiles give low/likely/high for each resort. Display "6–14 in, likely 9".
3. **Every place, not just ~500 resorts:** SNOTEL stations, backcountry zones (already searchable). Add trailheads and passes.

## Feature list (roughly in this order)
1. **Better resort pages:** hourly forecast for 3 days, temperature, wind, snow level, snow-to-liquid ratio ("powder quality" from our own ratio model), 15-day bars with range. Fix known weak spots (days 6–10 at Brighton, Deer Valley, Snowbasin via NBM snow level/ratio fields).
2. **Snow history & season totals:** SNOTEL depth and snowfall, percent of normal, last 24/48/72 h.
3. **"Where's the best snow?" views:** rank resorts by next 5 days, this weekend, nearest to me (browser location, nothing stored).
4. **Maps:** snowfall forecast map from our NBM data, NWS/MRMS radar (public domain), SNOTEL station map. Use an open map style (check the tile provider's license and attribution).
5. **Alerts:** "tell me when my resort is forecast ≥ X in". Web push first (PWA), email second. Needs consent, an unsubscribe, and the privacy policy updated. No accounts at first (store the choice and an anonymous token).
6. **Installable app:** PWA (home screen, offline cache) first; a native iOS wrapper later if traffic justifies it.
   - Dec 12: home-screen install done (web app manifest, 192/512 and maskable icons, theme colour, map shortcut). Offline cache (service worker) is in a pull request with a privacy-page line, since it stores page copies on the device.
7. **Avalanche links:** link each backcountry area to its official center (avalanche.org). Never summarize or replace avalanche forecasts.
   - Dec 12: every ski area page has a "Heading into the backcountry?" box: Utah links the Utah Avalanche Center, Colorado the CAIC, Canada Avalanche Canada's map, and other US states the avalanche.org list of centers (we don't guess which center covers a spot where a state has several). The home page backcountry notice links the same lists.
8. **Compare & share:** compare two resorts; nice share cards (the OG-image generator exists).
9. **Plain-language daily outlook per region**, written by our own pipeline from model data, clearly labelled as automated. Not written as if by a human forecaster.
10. **Revenue:** ads after consent (see `enableAds()`), then affiliate links (lodging, gear) and an optional paid tier later. Needs a real domain, reviewed legal pages, an ad network account.

## UI overhaul (started Dec 12, Kyle asked for a full site overhaul)
Quality bar: apps like OpenSnow and PowDay, used only for the common patterns (clear navigation, favourites first, big glanceable numbers, phone-first). Nothing copied: our own colours, layout, icons and words.
- **Look:** black and white with one blue accent (#2563eb) for actions and the active tab (Kyle's pick, Dec 13; replaced the navy and orange), our own snow-amount colour scale for numbers (unchanged), system fonts with heavy tabular numbers. Light and dark mode.
- **Navigation:** one sticky app bar on every page (logo, Forecasts, Snow map, Best snow, About, search); on phones a bottom tab bar (Home, Map, Best snow, Search). Shared in `chrome.py` and `chrome.css`.
- **Home:** search in the header, then My places as compact cards (big 24 h and 5-day numbers, a 10-day bar strip, tap for the full page), then the Best snow board, then browse by region.
- **Ski area page:** header with the three big totals and a star to save it; section tabs (Overview, Hour by hour, 15 days, Snow report); the 15 days as a bar chart first, with the table one tap away.
- **Name:** Kyle picked Whiteroom on Dec 12. The site shows it now; the repo, the address and the terms and privacy pages (in a PR) still say Pow Patrol until Kyle says otherwise. Logo: Kyle picked concept C (snowflake in brackets) on Dec 13; the site uses refined version C1 (black tile, white brackets, blue flake) in the top bar, icons and link preview. C2 to C4 are kept in the design folder if he wants to swap.
- **Steps:** 1 shared chrome (done Dec 12), 2 home page cards with big totals and a 10-day bar strip (done Dec 12), 3 ski area page with big totals, a save button, section tabs and a 15-day bar chart (done Dec 12), 4 map and state pages (state pages done Dec 12), 5 dark-mode and accessibility pass (faded days readable, focus ring, black-and-white theme checked in both modes, Dec 13). Next: home 15-day bars (done Dec 12), model-disagreement badge, accuracy page from our own log.

## Needs the owner (don't try to do these)
Buying a domain, signing up for ad networks or any paid service, legal review, creating accounts or API keys, paying for anything, anything that publishes under the owner's name beyond what's already live.

## Progress
- 2026-12-11: Resort pages and home-page cards show each day's high/low (°F at the spot's elevation), wind and gusts, snow level and snow ratio (`weather.json`). Next in item 1: 3-day hourly view, then a low/likely/high range, then the days 6–10 fix (pull request, it changes numbers).
- 2026-12-11: 3-day hourly chart (snow bars + temperature line, 3-hour table) on resort pages and home cards. Resort and state pages restyled to match the app (header with 5/10/15-day totals, cards, colored snow amounts); clearer day labels (Thu 10, not T10). Next in item 1: low/likely/high range (NBM publishes snowfall percentiles), then the days 6–10 fix.
- 2026-12-11: Polish: chart day labels no longer overlap, "updated" time shows in the visitor's own time zone, and chart.js links carry a version so a new chart shows right after deploy.
- 2026-12-11: Found the cause of the weak spots at Brighton, Deer Valley and Snowbasin: NBM files store every second grid row east-to-west, and we read those rows backwards, so about half of all places got NBM values from a point mirrored across the continent. Fixed in a pull request because it changes many forecasts (Jackson Hole's next 5 days went from 4" to 16" in a test build). The past-days cache is rebuilt once after the fix.
- 2026-12-11: Added a low, likely and high snowfall range for the next 3 days (resort pages and home cards), from the spread in NOAA's NBM probabilistic run around our own forecast. Waits on the row-order fix, since it reads the same grid.
- 2026-12-11: Started logging the forecast once a day (log/, first build of each Denver day, next 7 days plus the snowfall range), so a future accuracy page can score real history against SNOTEL.
- 2026-12-11: Resort pages show measured snow from up to 3 SNOTEL stations within 25 miles: depth, 3-day change, depth gains since Oct 1, water vs. the station's median, and a season chart (item 2 of Next).
- 2026-12-11: Snow map (map.html): NOAA NBM 5-day snowfall shading, state lines (Natural Earth), a dot per ski area colored by our own 5-day total, region buttons (West, Utah, Colorado, Tahoe, Northwest, Northern Rockies, Northeast, All), tap for the nearest ski area, and a top-10 list for the current view. Our own SVG, no map tiles or third-party scripts. Next: radar and a SNOTEL station layer (item 4).
- 2026-12-12: Snow map v2 after Kyle said the first one was weak: shaded terrain, towns, smooth snowfall colour with a gradient legend, 24 h / 3 day / 5 day toggle, labels for the snowiest ski areas in view instead of a sea of dots, drag/pinch/scroll zoom, a taller map on phones, hatching where NOAA has no forecast, and a pick card with 1/3/5-day totals. Still our own SVG and script, no tiles or third-party code.
- 2026-12-12: Snow map v3 after Kyle said v2 was slow to zoom and bad on phones: moved onto MapLibre GL JS (GPU-drawn, BSD licence, served from our own site) for smooth pinch zoom and pan. Shaded-terrain tiles (zoom 3-7), the NBM snowfall pictures redrawn in web mercator, a near full-screen map on phones with the 24 h / 3 day / 5 day switch and legend floating on the map, 40 px zoom buttons, a scrollable region row, a bottom card when you tap a ski area, and a Map button next to each ski area in the top-10 list. Still no third-party requests, so the privacy page is unchanged. Possible next step, as a PR with a privacy-page update: an optional detailed basemap (roads, more towns) from a free open tile host.
- 2026-12-12: Snow-to-liquid ratio, Utah first (pull request from `ratio-utah`): measured ratios on NOAA COOP snow boards (cleared daily) at 33 Utah stations, 10 winters. The old hand-set curve ran 27% high on cold days in held-out winters; the fitted one runs 5% high. Found on the way: SNOTEL daily depth gain is settled snow (median ratio 7 vs. about 11 on boards), so the future accuracy page should score water, not depth, or label depth as settled. Crest-level (700 hPa) air and wind added almost nothing. Next: big days (1" of water or more) still come out about 30% high on a 24-hour board, because heavy snow packs down within the day; a fix needs the daily total, NBM's share included, so it gets its own pull request.
- 2026-12-12: Home page "Where's the most snow" board (item 3): top 10 ski areas for the next 5 days, this weekend or the next 10 days, filtered by region, with the choice kept on this device. Also dropped 16 places that OpenStreetMap lists like ski areas but aren't (golf courses, snow-play and cross-country centres, a closed area); build_places.py now skips them. Next for item 3: "nearest to me" (browser location, used only on the device), which needs a line on the privacy page, so it goes in a pull request.
- 2026-12-12: Snow map "Snow stations" layer (item 4): a switch on the map shows every reporting SNOTEL station as a diamond coloured by this morning's measured snow depth, with depth labels when zoomed in; tap one for depth, the 3-day change and water vs. the station's normal, and a link to add it to My places. Data is the SNOTEL file we already build (stations.json, served from our site). Next in item 4: radar (a new data source, so a pull request).

## Working agreement
- Small steps, each deployed and checked on the live site (desktop and phone width).
- Prefer pull requests for risky changes (new data sources, legal text, anything touching ads, consent or privacy); ship routine UI and forecast improvements directly.
- Update this file when something is done or the plan changes.
