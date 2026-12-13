#!/usr/bin/env python3
"""Build forecast.json for Whiteroom from free, commercially usable sources.

  NBM (NOAA National Blend of Models)  public domain  -> days 1-11
  ECMWF IFS open data (CC BY 4.0)                     -> days 1-15, calibrated to NBM
  GFS (NOAA)                           public domain  -> fallback / past days
Both come from NOAA's open data on AWS. Only the few GRIB fields we need are downloaded
(byte ranges taken from each file's .idx), then read at the grid point nearest each location.

Past days use the 0-6 h forecast window of earlier NBM runs (the model's own analysis of
what just fell), kept in analysis.json so each run only fetches new cycles. Each past day's snow is then
scaled by how much water the nearest SNOTEL station actually measured against what the model had there
(USDA NRCS SNOTEL, public domain), because the model's water can miss a storm by a lot.
"""
import json, math, os, re, sys, time
from concurrent.futures import ThreadPoolExecutor
from datetime import date, datetime, timedelta, timezone
from zoneinfo import ZoneInfo

import numpy as np
import requests
import eccodes

HERE = os.path.dirname(os.path.abspath(__file__))
NBM = 'https://noaa-nbm-grib2-pds.s3.amazonaws.com/blend.{d}/{h:02d}/core/blend.t{h:02d}z.core.f{f:03d}.co.grib2'
# NBM's separate Alaska grid (same blend, public domain), used only for the snow map
NBM_AK = 'https://noaa-nbm-grib2-pds.s3.amazonaws.com/blend.{d}/{h:02d}/core/blend.t{h:02d}z.core.f{f:03d}.ak.grib2'
GFS = 'https://noaa-gfs-bdp-pds.s3.amazonaws.com/gfs.{d}/{h:02d}/atmos/gfs.t{h:02d}z.pgrb2.0p25.f{f:03d}'
NBM_MAX, GFS_MAX, ECM_MAX = 264, 384, 360
# HRRR (NOAA, 3 km, public domain, AWS Open Data): the 00/06/12/18z runs reach 48 h. Used only for the first two days.
HRRR = 'https://noaa-hrrr-bdp-pds.s3.amazonaws.com/hrrr.{d}/conus/hrrr.t{h:02d}z.wrfsfcf{f:02d}.grib2'
HRRR_MAX = 48
ECM = 'https://data.ecmwf.int/forecasts/{d}/{h:02d}z/ifs/0p25/oper/{d}{h:02d}0000-{f}h-oper-fc.grib2'
PAST_DAYS = 16
ANALYSIS_VERSION = 4   # v4: each cycle keeps snow and the water it stands for, per place
# Measured-water correction for past days (see measured_water_factors). PAST_CORRECTION=0 turns it off.
PAST_CORRECTION = os.environ.get('PAST_CORRECTION', '1') != '0'
PC_RADIUS_KM, PC_MAX_DZ_M = 25.0, 800.0     # a place uses a SNOTEL station this close and this similar in height
PC_MIN_MODEL_IN = 0.10                       # model water over the 3-day window needed before we trust a ratio
PC_CLIP = (0.85, 2.5)                        # the most a past day can be scaled down or up
PC_MISS = 0.6                                # a storm the station did not see at all can come down this far
# NBM probabilistic ("qmd") files: precipitation percentiles over multi-day windows, 00z and 12z runs only.
# Same NOAA National Blend of Models dataset as above (public domain, NOAA open data on AWS); used only for the
# low/likely/high range, never for the daily snow amounts.
QMD = 'https://noaa-nbm-grib2-pds.s3.amazonaws.com/blend.{d}/{h:02d}/qmd/blend.t{h:02d}z.qmd.f{f:03d}.co.grib2'
RANGE_PCT = {'10% level': 'lo', '50% level': 'md', '90% level': 'hi'}
WEIGHT = {'nbm': 3.0, 'ecm': 1.0}   # blend weights where both models exist
# First two and a half days: NBM, GFS, HRRR and ECMWF together, each shifted to the place's own elevation. Weights from
# scoring 00z runs against NOAA COOP snow boards near ski areas in winters 2024-25 and 2025-26
# (study/NEAR_TERM_BLEND.md). HRRR stops at 48 h; past that the other three share its weight (0.5/0.25/0.25).
NEAR_HOURS = 60
NEAR_WEIGHT = {'nbm': 0.4, 'gfs': 0.2, 'hrrr': 0.2, 'ecm': 0.2}
LONG_RANGE = 0.5                     # days 11-15 ran about twice OpenSnow's totals in the hobby build: cut in half
SESSION = requests.Session()

# Snow-to-liquid ratio by 2 m temperature (F), with a wind cut. From 6 F to 30 F the values are measured: NOAA COOP
# snow boards (cleared daily, snow melted for its water) at 33 Utah stations, water years 2016-2023, checked on
# 2024-2026; see tools/ratio_study.py and study/RATIO_STUDY.md (NOAA GHCN-Daily, public domain). The old hand-set
# curve peaked at 18 near 18 F and ran 27% high on cold days in the held-out winters; this one runs 5% high.
# 0 F and the changeover to rain above 30 F are still hand-set (a daily mean temperature can't test them).
SLR = [[0, 13], [6, 14.2], [10, 14.3], [14, 14.2], [18, 13.3], [22, 12.3], [26, 11.5], [30, 10.3], [32, 8], [35, 0]]


# Big days: a snow board read once a day loses depth on heavy days as the new snow packs down under itself. Factor on
# the day's snow (inches): measured / predicted on the same Utah COOP boards, water years 2016-2023; on the held-out
# 2024-2026 winters it took days with 1" of water or more from 32% high to 5% high (study/RATIO_STUDY.md).
COMPACT = [[7.3, 1.0], [10.4, 0.89], [13.6, 0.83], [17.6, 0.77], [23.5, 0.76]]


def compact(blocks):
    """6-hour snow blocks {end: inches per place} -> the same blocks with the big-day factor applied. Each block takes
    the factor for the 24 hours around it (the block before, itself and the two after), so a day's blocks add up to
    about what a once-a-day board shows, and the daily totals, hourly chart and 3-day range stay in step."""
    h6 = timedelta(hours=6)
    out = {}
    for e, arr in blocks.items():
        s24 = sum(np.nan_to_num(blocks[e + k * h6]) for k in (-1, 0, 1, 2) if e + k * h6 in blocks)
        f = np.interp(s24, [p[0] for p in COMPACT], [p[1] for p in COMPACT])
        out[e] = arr * f
    return out


def ratio(t, wind):
    if t <= SLR[0][0]:
        r = SLR[0][1]
    elif t >= SLR[-1][0]:
        return 0.0
    else:
        for (a, x), (b, y) in zip(SLR, SLR[1:]):
            if t <= b:
                r = x + (y - x) * (t - a) / (b - a)
                break
    return r * (1 - min(.3, max(0, (wind or 0) - 15) * .012))


def slr_curve(tf, mph):
    """ratio() for arrays of temperature (F) and wind (mph): NaN where the temperature is missing. Display only:
    weather.json uses it to estimate snow quality on days the NBM gives no ratio; snow amounts don't use it."""
    tf = np.asarray(tf, float)
    r = np.interp(tf, [a for a, _ in SLR], [b for _, b in SLR])
    r = np.where(tf <= SLR[0][0], SLR[0][1], r)
    r = r * (1 - np.clip((np.nan_to_num(mph) - 15) * .012, 0, .3))
    return np.where(np.isnan(tf), np.nan, r)


def get(url, headers=None, tries=4):
    for i in range(tries):
        try:
            r = SESSION.get(url, headers=headers, timeout=60)
            if r.status_code in (200, 206):
                return r
            if r.status_code == 404:
                return None
        except requests.RequestException:
            pass
        time.sleep(2 ** i)
    return None


def idx_lines(url):
    r = get(url + '.idx')
    if not r:
        return None
    rows = []
    for ln in r.text.strip().splitlines():
        p = ln.split(':')
        rows.append((int(p[1]), p))
    return rows


def fetch_fields(url, want):
    """want(parts) -> key or None. Returns {key: grib bytes}."""
    rows = idx_lines(url)
    if rows is None:
        return None
    out = {}
    for i, (off, p) in enumerate(rows):
        key = want(p)
        if key is None or key in out:
            continue
        end = rows[i + 1][0] - 1 if i + 1 < len(rows) else ''
        r = get(url, headers={'Range': f'bytes={off}-{end}'})
        if r is None:
            if key in EXTRA:       # a missing weather extra must never cost us the snow fields
                continue
            return None
        out[key] = r.content
    return out


class Grid:
    """Nearest-grid-point lookup (KD-tree), built once per grid from the first message read."""
    def __init__(self, points):
        self.points = points
        self.idx = None
        self.dist = None
        self.acc = None        # full-grid running sum for the snow map (NBM only)
        self.acc_steps = 0
        self.acc_win = {}      # forecast hour -> copy of the running sum at that hour

    def index(self, gid):
        if self.idx is None:
            from scipy.spatial import cKDTree
            lat = np.radians(eccodes.codes_get_array(gid, 'latitudes'))
            lon = np.radians(eccodes.codes_get_array(gid, 'longitudes'))
            xyz = lambda la, lo: np.column_stack([np.cos(la) * np.cos(lo), np.cos(la) * np.sin(lo), np.sin(la)])
            tree = cKDTree(xyz(lat, lon))
            q = xyz(np.radians([p['la'] for p in self.points]), np.radians([p['lo'] for p in self.points]))
            d, i = tree.query(q)
            self.idx = i
            self.dist = d * 6371.0   # km
            self.cell_lat = np.degrees(lat[i])
            self.cell_lon = (np.degrees(lon[i]) + 180) % 360 - 180
        return self.idx

    def read(self, blob, accumulate=False):
        gid = eccodes.codes_new_from_message(blob)
        try:
            idx = self.index(gid)
            vals = eccodes.codes_get_values(gid)
            # NBM GRIB files use "alternative row scanning": every second row is stored east-to-west. eccodes returns
            # the values in stored order but the latitudes/longitudes in plain order, so flip those rows back first.
            # Without this, half of all places read a point mirrored across the continent.
            if eccodes.codes_is_defined(gid, 'alternativeRowScanning') and eccodes.codes_get(gid, 'alternativeRowScanning') == 1:
                ni, nj = eccodes.codes_get(gid, 'Ni'), eccodes.codes_get(gid, 'Nj')
                vals = vals.reshape(nj, ni).copy()
                vals[1::2] = vals[1::2, ::-1]
                vals = vals.ravel()
            if accumulate:   # the forecast hour this 6-hour step ends at
                full = np.where(vals > 1e10, 0.0, vals).astype(np.float32)
                self.shape = (eccodes.codes_get(gid, 'Nj'), eccodes.codes_get(gid, 'Ni'))
                self.acc = full if self.acc is None else self.acc + full
                self.acc_steps += 1
                if accumulate in MAP_WINDOWS:
                    self.acc_win[accumulate] = (self.acc.copy(), self.acc_steps * 6)
            out = vals[idx].astype(float)
            out[out > 1e10] = np.nan   # GRIB "missing" marker
            return out
        finally:
            eccodes.codes_release(gid)


def acc_window(p, hours):
    m = re.match(r'(\d+)-(\d+) hour acc', p[5])
    return bool(m) and int(m.group(2)) - int(m.group(1)) == hours


def want_nbm(p):
    if p[3] == 'APCP' and p[4] == 'surface' and acc_window(p, 6) and p[6] == '':
        return 'apcp'
    if p[3] == 'ASNOW' and p[4] == 'surface' and acc_window(p, 6) and p[6] == '':
        return 'asnow'
    if p[3] == 'TMP' and p[4] == '2 m above ground' and p[6] == '':
        return 'tmp'
    if p[3] == 'WIND' and p[4] == '10 m above ground' and p[6] == '':
        return 'wind'
    # extras for the daily weather table (not used for snow amounts)
    if p[3] == 'GUST' and p[4] == '10 m above ground' and p[6] == '':
        return 'gust'
    if p[3] == 'SNOWLVL' and p[6] == '':
        return 'snowlvl'
    if p[3] == 'SNOWLR' and p[4] == 'surface' and p[6] == '':
        return 'slr'
    return None


def want_gfs(p):
    if p[3] == 'APCP' and p[4] == 'surface' and acc_window(p, 6):
        return 'apcp'
    if p[3] == 'TMP' and p[4] == '2 m above ground':
        return 'tmp'
    if p[3] == 'UGRD' and p[4] == '10 m above ground':
        return 'u'
    if p[3] == 'VGRD' and p[4] == '10 m above ground':
        return 'v'
    return None


def decode(grid, blobs, kind):
    """-> (liquid mm, deg C, wind m/s) arrays over all points."""
    apcp = grid.read(blobs['apcp'])
    tmp = grid.read(blobs['tmp']) - 273.15
    if kind == 'nbm':
        wind = grid.read(blobs['wind'])
        # NBM publishes its own snowfall (metres): use it, it handles the rain/snow line better than a temperature ramp
        asn = grid.read(blobs['asnow']) * 39.3701 if 'asnow' in blobs else None
        return apcp, tmp, wind, asn
    else:
        wind = np.hypot(grid.read(blobs['u']), grid.read(blobs['v']))
    return apcp, tmp, wind


def decode_extra(grid, blobs):
    """NBM extras for the daily weather table: gust (m/s), snow level (m above sea level), snow-to-liquid ratio."""
    return {k: grid.read(blobs[k]) for k in ('gust', 'snowlvl', 'slr') if k in blobs}


MAP_HOURS = 120   # the snow map shows NBM snowfall for the first 5 days of the run
MAP_WINDOWS = (24, 72, 120)   # one picture per window: next 1, 3 and 5 days
# Colour ramp (inches -> RGBA), blended on a log scale; under the first stop is clear. Whiteroom's own palette:
# sky blue through royal blue for ordinary storms, violet to magenta for big ones.
MAP_STOPS = [(0.5, (147, 197, 253, 0)), (1, (147, 197, 253, 150)), (3, (96, 165, 250, 175)), (6, (59, 130, 246, 190)),
             (12, (37, 99, 235, 205)), (18, (124, 58, 237, 212)), (24, (168, 85, 247, 218)), (36, (217, 70, 239, 224)),
             (60, (244, 114, 182, 230))]


def ramp(a):
    """inches array -> uint8 RGBA array, colours blended between MAP_STOPS on a log scale."""
    xs = np.log([s for s, _ in MAP_STOPS])
    v = np.log(np.clip(a, MAP_STOPS[0][0], MAP_STOPS[-1][0]))
    out = np.zeros(a.shape + (4,), np.uint8)
    for c in range(4):
        out[..., c] = np.interp(v, xs, [rgba[c] for _, rgba in MAP_STOPS]).round().astype(np.uint8)
    out[a < MAP_STOPS[0][0]] = 0
    return out


# Snow map picture area and size, in web mercator (what the map page's MapLibre map uses): lower 48 and southern Canada
MAP_BOUNDS = (-130.0, 21.0, -60.0, 57.0)   # west, south, east, north (past the grid on every side, so its edge shows as stripes)
MAP_W = 2400                                 # about 2.5 km per pixel at 40N, the NBM grid's own spacing


def lcc_grid_xy(lat, lon):
    """lat/lon (deg, arrays) -> fractional (column, row) on NOAA's NBM CONUS grid: Lambert conformal on a sphere of
    radius 6371200 m, tangent at 25N, centre longitude 265E, 2539.703 m cells, first point 19.229N 233.7234E, rows
    running south to north (the order Grid reads them)."""
    R, lat1, lov, d = 6371200.0, math.radians(25), 265.0, 2539.703
    n = math.sin(lat1)
    k = math.cos(lat1) * math.tan(math.pi / 4 + lat1 / 2) ** n / n

    def xy(la, lo):
        rho = R * k / np.tan(np.pi / 4 + np.radians(la) / 2) ** n
        th = n * np.radians(((lo - lov + 180) % 360) - 180)
        return rho * np.sin(th), -rho * np.cos(th)
    x0, y0 = xy(19.229, 233.7234)
    x, y = xy(lat, lon)
    return (x - x0) / d, (y - y0) / d


def lcc_lonlat(col, row):
    """Inverse of lcc_grid_xy: fractional (column, row) on the NBM CONUS grid -> (lon, lat) in degrees."""
    R, lat1, lov, d = 6371200.0, math.radians(25), 265.0, 2539.703
    n = math.sin(lat1)
    k = math.cos(lat1) * math.tan(math.pi / 4 + lat1 / 2) ** n / n
    rho0 = R * k / math.tan(math.pi / 4 + math.radians(19.229) / 2) ** n
    th0 = n * math.radians(((233.7234 - lov + 180) % 360) - 180)
    x = np.asarray(col, float) * d + rho0 * math.sin(th0)
    y = np.asarray(row, float) * d - rho0 * math.cos(th0)
    rho, th = np.hypot(x, -y), np.arctan2(x, -y)
    lat = np.degrees(2 * np.arctan((R * k / rho) ** (1 / n)) - np.pi / 2)
    lon = (lov + np.degrees(th / n) + 180) % 360 - 180
    return lon, lat


# NBM Alaska grid: polar stereographic on a sphere of radius 6371200 m, true at 60N, centre longitude 210E,
# 2976.56 m cells, 1649 x 1105, first point 40.53N 181.429E, rows south to north. Longitudes here run continuously
# west of 180 (e.g. -190 for 170E) so the grid never wraps.
AK_R, AK_LAD, AK_LOV, AK_D, AK_LA0, AK_LO0 = 6371200.0, 60.0, 210.0, 2976.56, 40.53, 181.429


def _ps_xy(la, lo):
    rho = AK_R * (1 + math.sin(math.radians(AK_LAD))) * np.tan(np.pi / 4 - np.radians(la) / 2)
    th = np.radians(lo - AK_LOV)
    return rho * np.sin(th), -rho * np.cos(th)


def ak_grid_xy(lat, lon):
    """lat/lon (deg) -> fractional (column, row) on the NBM Alaska grid."""
    x0, y0 = _ps_xy(AK_LA0, AK_LO0)
    x, y = _ps_xy(np.asarray(lat, float), np.asarray(lon, float))
    return (x - x0) / AK_D, (y - y0) / AK_D


def ak_lonlat(col, row):
    """Inverse of ak_grid_xy -> (lon, lat), lon continuous between about -210 and -90."""
    x0, y0 = _ps_xy(AK_LA0, AK_LO0)
    x = np.asarray(col, float) * AK_D + x0
    y = np.asarray(row, float) * AK_D + y0
    lat = 90 - 2 * np.degrees(np.arctan(np.hypot(x, y) / (AK_R * (1 + math.sin(math.radians(AK_LAD))))))
    lon = AK_LOV + np.degrees(np.arctan2(x, -y))
    return lon - 360, lat


def _simplify(pts, tol):
    """Douglas-Peucker on an (n, 2) array, keeping the ends."""
    if len(pts) < 4:
        return pts
    keep = np.zeros(len(pts), bool)
    keep[0] = keep[-1] = True
    stack = [(0, len(pts) - 1)]
    while stack:
        a, b = stack.pop()
        if b <= a + 1:
            continue
        seg = pts[b] - pts[a]
        L = np.hypot(*seg)
        q = pts[a + 1:b] - pts[a]
        dist = np.abs(seg[0] * q[:, 1] - seg[1] * q[:, 0]) / L if L > 0 else np.hypot(q[:, 0], q[:, 1])
        i = int(np.argmax(dist))
        if dist[i] > tol:
            m = a + 1 + i
            keep[m] = True
            stack += [(a, m), (m, b)]
    return pts[keep]


def snow_contours(a, stops, tol=0.15, min_area=1.0, up=2, lonlat=None):
    """Snowfall (inches, NBM grid rows x columns) -> GeoJSON features, one MultiPolygon per colour band, so the map can
    draw sharp band edges at any zoom instead of stretching a picture. The field is smoothed a little first (about one
    grid cell) so edges follow the terrain without the grid's stair steps. lonlat maps the grid's (column, row) to
    (lon, lat): the CONUS grid's by default, ak_lonlat for the Alaska grid. Display only."""
    lonlat = lonlat or lcc_lonlat
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    from matplotlib.path import Path
    from scipy.ndimage import gaussian_filter, zoom
    a = gaussian_filter(np.nan_to_num(a), 0.8)
    nj0, ni0 = a.shape
    # contour on a grid `up` times finer (cubic), so band edges come out as smooth curves rather than 2.5 km straight cuts
    a = zoom(a, up, order=3, prefilter=False).astype(np.float32)
    sj, si = (nj0 - 1) / (a.shape[0] - 1), (ni0 - 1) / (a.shape[1] - 1)
    levels = [s_ for s_, _ in stops] + [1e4]
    fig = plt.figure()
    cs = plt.contourf(a, levels=levels)
    feats = []
    for k, path in enumerate(cs.get_paths()):
        rings = []
        for ring in path.to_polygons(closed_only=True):
            r = _simplify(np.asarray(ring) * (si, sj), tol)   # back to the NBM grid's own (column, row)
            if len(r) < 4:
                continue
            x, y = r[:, 0], r[:, 1]
            area = 0.5 * abs(np.dot(x, np.roll(y, 1)) - np.dot(y, np.roll(x, 1)))
            if area < min_area:
                continue
            rings.append((area, r))
        rings.sort(key=lambda t: -t[0])
        # nest the rings: a ring inside an odd number of others is a hole of its smallest container
        boxes = [(r[:, 0].min(), r[:, 1].min(), r[:, 0].max(), r[:, 1].max()) for _, r in rings]
        paths = [Path(r) for _, r in rings]
        parent, depth = [-1] * len(rings), [0] * len(rings)
        for i, (_, r) in enumerate(rings):
            px, py = r[0]
            for j in range(i - 1, -1, -1):   # smaller containers come later in the sorted list, so walk back
                b = boxes[j]
                if b[0] <= px <= b[2] and b[1] <= py <= b[3] and paths[j].contains_point((px, py)):
                    parent[i], depth[i] = j, depth[j] + 1
                    break
        polys = {}
        for i, (_, r) in enumerate(rings):
            lon, lat = lonlat(r[:, 0], r[:, 1])
            coords = [[round(float(u), 3), round(float(v), 3)] for u, v in zip(lon, lat)]
            if coords[0] != coords[-1]:
                coords.append(coords[0])
            if depth[i] % 2 == 0:
                polys[i] = [coords]
            elif parent[i] in polys:
                polys[parent[i]].append(coords)
        if polys:
            feats.append({'type': 'Feature', 'properties': {'v': levels[k], 'c': '#%02x%02x%02x' % stops[k][1][:3]},
                          'geometry': {'type': 'MultiPolygon', 'coordinates': list(polys.values())}})
    plt.close(fig)
    return feats



def _grid_edge(lonlat, ni, nj):
    """The outline of a model grid as (lon, lat) points, walking its four edges."""
    e = np.concatenate([np.c_[np.linspace(0, ni - 1, 120), np.zeros(120)], np.c_[np.full(90, ni - 1), np.linspace(0, nj - 1, 90)],
                        np.c_[np.linspace(ni - 1, 0, 120), np.full(120, nj - 1)], np.c_[np.zeros(90), np.linspace(nj - 1, 0, 90)]])
    lon, lat = lonlat(e[:, 0], e[:, 1])
    return list(zip(np.round(lon, 3).tolist(), np.round(lat, 3).tolist()))


AK_WEST = -179.5    # the map stops at the date line; the far Aleutians west of it are left off


def coverage_off(conus_shape, ak_shape=None):
    """GeoJSON feature for everywhere the map has no NOAA forecast (drawn hatched grey, "no forecast" rather than
    "no snow"): a frame round the map minus the CONUS grid and, when we have it, the Alaska grid."""
    from shapely.geometry import Polygon, box, mapping
    from shapely.ops import unary_union
    nj, ni = conus_shape
    cover = [Polygon(_grid_edge(lcc_lonlat, ni, nj))]
    if ak_shape is not None:
        cover.append(Polygon(_grid_edge(ak_lonlat, ak_shape[1], ak_shape[0])).intersection(box(AK_WEST, -5, -5, 85)))
    off = box(-179.9, -5, -5, 80).difference(unary_union(cover).buffer(0))
    geom = mapping(off)
    rnd = lambda c: [[round(x, 3), round(y, 3)] for x, y in c]
    if geom['type'] == 'Polygon':
        geom = {'type': 'Polygon', 'coordinates': [rnd(r) for r in geom['coordinates']]}
    else:
        geom = {'type': 'MultiPolygon', 'coordinates': [[rnd(r) for r in p] for p in geom['coordinates']]}
    return {'type': 'Feature', 'properties': {'off': 1}, 'geometry': geom}


def want_ak_snow(p):
    return 'asnow' if p[3] == 'ASNOW' and p[4] == 'surface' and acc_window(p, 6) and p[6] == '' else None


def ak_snow_windows(cycle, conus_shape):
    """NOAA NBM snowfall on its Alaska grid (public domain), summed over the same windows as the main map.
    -> {hour: (inches, rows x columns, hours covered)}, or {} when the files aren't there. Cells that the CONUS grid also
    covers are set to 0 here so the two layers never draw over each other, and so is everything west of the date line."""
    def one(f):
        b = fetch_fields(NBM_AK.format(d=cycle.strftime('%Y%m%d'), h=cycle.hour, f=f), want_ak_snow)
        if not b or 'asnow' not in b:
            return f, None
        gid = eccodes.codes_new_from_message(b['asnow'])
        try:
            ni, nj = eccodes.codes_get(gid, 'Ni'), eccodes.codes_get(gid, 'Nj')
            v = eccodes.codes_get_values(gid).reshape(nj, ni).copy()
            if eccodes.codes_is_defined(gid, 'alternativeRowScanning') and eccodes.codes_get(gid, 'alternativeRowScanning') == 1:
                v[1::2] = v[1::2, ::-1]
        finally:
            eccodes.codes_release(gid)
        return f, np.where(v > 1e10, 0.0, v).astype(np.float32) * 39.3701
    steps = list(range(6, MAP_HOURS + 1, 6))
    with ThreadPoolExecutor(6) as ex:
        got = dict(ex.map(one, steps))
    out, acc, n = {}, None, 0
    for f in steps:
        if got[f] is None:          # stop at the first missing step so a window never claims hours it lacks
            print(f'  Alaska snow map: missing f{f:03d}', file=sys.stderr)
            break
        acc = got[f] if acc is None else acc + got[f]
        n += 1
        if f in MAP_WINDOWS:
            out[f] = (acc.copy(), n * 6)
    if out:
        nj, ni = acc.shape
        jj, ii = np.mgrid[0:nj, 0:ni]
        lon, lat = ak_lonlat(ii, jj)
        c, r = lcc_grid_xy(lat, lon)
        mask = ((c >= 0) & (c <= conus_shape[1] - 1) & (r >= 0) & (r <= conus_shape[0] - 1)) | (lon < AK_WEST)
        out = {h: (np.where(mask, 0.0, a), hrs) for h, (a, hrs) in out.items()}
    return out


def write_snowmap(grid, places, cycle):
    """snowmap-24/72/120.webp + snowmap.json: NOAA NBM's own snowfall (ASNOW, public domain) summed over the next
    1, 3 and 5 days, resampled from its Lambert grid onto web mercator over MAP_BOUNDS so the map page can lay it
    straight onto its map. snowmap.json gives the run, the bounds, the hours each picture covers and the colour stops."""
    from PIL import Image
    from scipy.ndimage import map_coordinates
    if not grid.acc_win:
        print('snow map skipped: no NBM snowfall', file=sys.stderr)
        return
    nj, ni = grid.shape
    w, s, e, n = MAP_BOUNDS
    merc = lambda la: np.log(np.tan(np.pi / 4 + np.radians(la) / 2))
    H = int(round(MAP_W * (merc(n) - merc(s)) / np.radians(e - w)))
    lon = w + (np.arange(MAP_W) + .5) / MAP_W * (e - w)
    my = merc(n) - (np.arange(H) + .5) / H * (merc(n) - merc(s))
    lat = np.degrees(2 * np.arctan(np.exp(my)) - np.pi / 2)
    LON, LAT = np.meshgrid(lon, lat)
    col, row = lcc_grid_xy(LAT, LON)
    off = (col < 0) | (col > ni - 1) | (row < 0) | (row > nj - 1)
    yy, xx = np.mgrid[0:H, 0:MAP_W]
    stripes = (xx + yy) % 10 < 3
    try:
        akw = ak_snow_windows(cycle, grid.shape)
    except Exception as ex_:
        print(f'Alaska snow map skipped: {ex_!r}', file=sys.stderr)
        akw = {}
    try:
        cov = coverage_off(grid.shape, next(iter(akw.values()))[0].shape if akw else None)
    except Exception as ex_:
        print(f'snow map coverage frame skipped: {ex_!r}', file=sys.stderr)
        cov = None
    wins, akwins = {}, {}
    for hr, (acc, hours) in sorted(grid.acc_win.items()):
        a = map_coordinates(acc.reshape(nj, ni) * 39.3701, [row, col], order=1, cval=np.nan, prefilter=False)
        img = ramp(np.nan_to_num(a, nan=0.0))
        img[off & stripes] = (110, 122, 145, 70)   # faint hatching outside NOAA's grid: "no forecast here", not "no snow"
        name = f'snowmap-{hr}.webp'
        Image.fromarray(img, 'RGBA').save(os.path.join(HERE, name), 'WEBP', quality=80, method=4)
        wins[hr] = {'f': name, 'h': hours}
        try:   # sharp vector bands for the interactive map; the picture stays as the fallback for browsers without WebGL
            feats = snow_contours(acc.reshape(nj, ni) * 39.3701, MAP_STOPS[1:]) + ([cov] if cov else [])
            vname = f'snowmap-{hr}-bands.json'
            json.dump({'type': 'FeatureCollection', 'features': feats}, open(os.path.join(HERE, vname), 'w'), separators=(',', ':'))
            wins[hr]['v'] = vname
        except Exception as ex_:
            print(f'snow map bands skipped ({hr} h): {ex_!r}', file=sys.stderr)
        if hr in akw:
            try:
                a, hrs = akw[hr]
                aname = f'snowmap-ak-{hr}-bands.json'
                json.dump({'type': 'FeatureCollection', 'features': snow_contours(a, MAP_STOPS[1:], lonlat=ak_lonlat)},
                          open(os.path.join(HERE, aname), 'w'), separators=(',', ':'))
                akwins[hr] = {'v': aname, 'h': hrs}
            except Exception as ex_:
                print(f'Alaska snow map bands skipped ({hr} h): {ex_!r}', file=sys.stderr)
    json.dump({'cycle': cycle.strftime('%Y-%m-%dT%HZ'), 'bounds': list(MAP_BOUNDS), 'win': wins, 'ak': {'win': akwins},
               'stops': [[s_, '#%02x%02x%02x' % rgba[:3]] for s_, rgba in MAP_STOPS[1:]]},
              open(os.path.join(HERE, 'snowmap.json'), 'w'), separators=(',', ':'))
    print('snow map:', MAP_W, 'x', H, 'windows', {k: v['h'] for k, v in wins.items()}, 'Alaska', {k: v['h'] for k, v in akwins.items()})


NEED = {'nbm': {'apcp', 'tmp', 'wind'}, 'gfs': {'apcp', 'tmp', 'u', 'v'}}


EXTRA = {'gust', 'snowlvl', 'slr'}


def fetch_blobs(urlfmt, kind, cycle, f, extras=True):
    url = urlfmt.format(d=cycle.strftime('%Y%m%d'), h=cycle.hour, f=f)
    want = want_gfs if kind != 'nbm' else want_nbm if extras else (lambda p: None if want_nbm(p) in EXTRA else want_nbm(p))
    blobs = fetch_fields(url, want)
    return blobs if blobs and NEED[kind] <= set(blobs) else None


HOURLY_MAX = 72   # NBM files are hourly out to 48 h, then 3-hourly


def want_hourly(p):
    """Hourly NBM fields for the 3-day hourly view (public domain)."""
    if p[3] == 'APCP' and p[4] == 'surface' and acc_window(p, 1) and p[6] == '':
        return 'apcp'
    if p[3] == 'TMP' and p[4] == '2 m above ground' and p[6] == '':
        return 'tmp'
    if p[3] == 'WIND' and p[4] == '10 m above ground' and p[6] == '':
        return 'wind'
    if p[3] == 'GUST' and p[4] == '10 m above ground' and p[6] == '':
        return 'gust'
    if p[3] == 'SNOWLVL' and p[6] == '':
        return 'snowlvl'
    return None


def hourly_series(cycle, grid, workers=8):
    """valid time -> {field: array} for NBM hours 1..HOURLY_MAX. Hours that fail are left out."""
    def one(f):
        url = NBM.format(d=cycle.strftime('%Y%m%d'), h=cycle.hour, f=f)
        b = fetch_fields(url, want_hourly)
        return f, b if b and {'apcp', 'tmp', 'wind'} <= set(b) else None
    out = {}
    with ThreadPoolExecutor(workers) as ex:
        for f, b in ex.map(one, list(range(1, 49)) + list(range(51, HOURLY_MAX + 1, 3))):   # hourly files, then 3-hourly
            if b is None:
                print(f'  missing hourly nbm f{f:03d}', file=sys.stderr)
                continue
            out[cycle + timedelta(hours=f)] = {k: grid.read(v) for k, v in b.items()}
    return out


def latest_cycle(urlfmt, maxf, now):
    t = now.replace(minute=0, second=0, microsecond=0)
    t -= timedelta(hours=t.hour % 6)
    for _ in range(8):
        if get(urlfmt.format(d=t.strftime('%Y%m%d'), h=t.hour, f=maxf) + '.idx'):
            return t
        t -= timedelta(hours=6)
    raise SystemExit('no complete cycle found for ' + urlfmt)


def want_hrrr(p):
    # HRRR files carry precipitation summed from the start of the run (0-N h, written '0-1 day' at 24 h); 6 h amounts
    # are differences
    if p[3] == 'APCP' and p[4] == 'surface' and re.match(r'0-\d+ (hour|day) acc', p[5]):
        return 'apcp'
    if p[3] == 'TMP' and p[4] == '2 m above ground':
        return 'tmp'
    if p[3] == 'HGT' and p[4] == 'surface':
        return 'hgt'
    return None


def hrrr_series(cycle, grid, workers=4):
    """valid_end -> (6 h liquid mm, 2 m deg C) per place for one HRRR run, plus the model terrain height (m)."""
    def one(f):
        b = fetch_fields(HRRR.format(d=cycle.strftime('%Y%m%d'), h=cycle.hour, f=f), want_hrrr)
        return f, b if b and {'apcp', 'tmp', 'hgt'} <= set(b) else None
    got = {}
    first = one(6)
    if first[1] is None:
        return {}, None
    got[6] = first[1]
    hgt = grid.read(first[1]['hgt'])                 # first read sets up the grid index
    with ThreadPoolExecutor(workers) as ex:
        for f, b in ex.map(one, range(12, HRRR_MAX + 1, 6)):
            if b is not None:
                got[f] = b
            else:
                print(f'  missing hrrr f{f:02d}', file=sys.stderr)
    out, prev = {}, (0, None)
    for f in sorted(got):
        tot = grid.read(got[f]['apcp'])
        if f - prev[0] == 6:
            mm = tot if prev[1] is None else np.clip(tot - prev[1], 0, None)
            out[cycle + timedelta(hours=f)] = (mm, grid.read(got[f]['tmp']) - 273.15)
        prev = (f, tot)
    return out, hgt


def model_series(urlfmt, kind, cycle, maxf, grid, workers=8, extra=None):
    """valid_end -> decoded arrays, for one model run, 6-hourly. If `extra` is a dict, NBM extras are put in it by valid time."""
    fh = list(range(6, maxf + 1, 6))
    first = fetch_blobs(urlfmt, kind, cycle, fh[0])
    res = {fh[0]: decode(grid, first, kind)}          # first one sets up the grid index
    if kind == 'nbm' and 'asnow' in first:
        grid.read(first['asnow'], accumulate=fh[0])
    if extra is not None:
        extra[cycle + timedelta(hours=fh[0])] = decode_extra(grid, first)
    with ThreadPoolExecutor(workers) as ex:
        for f, blobs in zip(fh[1:], ex.map(lambda f: fetch_blobs(urlfmt, kind, cycle, f), fh[1:])):
            if blobs:
                res[f] = decode(grid, blobs, kind)
                if kind == 'nbm' and f <= MAP_HOURS and 'asnow' in blobs:
                    grid.read(blobs['asnow'], accumulate=f)   # full-grid NBM snowfall for the snow map
                if extra is not None:
                    extra[cycle + timedelta(hours=f)] = decode_extra(grid, blobs)
            else:
                print(f'  missing {kind} f{f:03d}', file=sys.stderr)
    return {cycle + timedelta(hours=f): v for f, v in sorted(res.items())}


def fetch_ecm(cycle, f):
    """ECMWF open data (CC BY 4.0): total precipitation, 2 m temperature, 10 m wind at one step."""
    url = ECM.format(d=cycle.strftime('%Y%m%d'), h=cycle.hour, f=f)
    r = get(url[:-len('grib2')] + 'index')
    if not r:
        return None
    rows = [json.loads(x) for x in r.text.splitlines() if x.strip()]
    keymap = {'tp': 'tp', '2t': 't2', '10u': 'u', '10v': 'v'}
    out = {}
    for row in rows:
        if row.get('levtype') == 'sfc' and row['param'] in keymap:
            b = get(url, headers={'Range': f"bytes={row['_offset']}-{row['_offset'] + row['_length'] - 1}"})
            if b is None:
                return None
            out[keymap[row['param']]] = b.content
    return out if {'tp', 't2', 'u', 'v'} <= set(out) else None


def fetch_ecm_terrain(cycle):
    url = ECM.format(d=cycle.strftime('%Y%m%d'), h=cycle.hour, f=0)
    r = get(url[:-len('grib2')] + 'index')
    if not r:
        return None
    for x in r.text.splitlines():
        row = json.loads(x)
        if row.get('param') == 'z' and row.get('levtype') == 'sfc':
            b = get(url, headers={'Range': f"bytes={row['_offset']}-{row['_offset'] + row['_length'] - 1}"})
            return b.content if b else None
    return None


def ecm_series(cycle, grid, workers=8):
    """valid_end -> (6-hour liquid mm, deg C, wind m/s) per point. ECMWF precipitation accumulates from step 0."""
    steps = list(range(6, ECM_MAX + 1, 6))
    with ThreadPoolExecutor(workers) as ex:
        blobs = list(ex.map(lambda f: fetch_ecm(cycle, f), steps))
    cum, res = {0: 0.0}, {}
    for f, bl in zip(steps, blobs):
        if not bl:
            print(f'  missing ecmwf step {f}', file=sys.stderr)
            continue
        cum[f] = grid.read(bl['tp']) * 1000
        t = grid.read(bl['t2']) - 273.15
        w = np.hypot(grid.read(bl['u']), grid.read(bl['v']))
        if f - 6 in cum:
            res[f] = (np.clip(cum[f] - cum[f - 6], 0, None), t, w)
    return {cycle + timedelta(hours=f): v for f, v in res.items()}


def latest_ecm_cycle(now):
    t = now.replace(minute=0, second=0, microsecond=0)
    t -= timedelta(hours=t.hour % 12)
    for _ in range(6):
        url = ECM.format(d=t.strftime('%Y%m%d'), h=t.hour, f=ECM_MAX)
        if get(url[:-len('grib2')] + 'index'):
            return t
        t -= timedelta(hours=12)
    return None


def latest_qmd_cycle(now, last_day):
    """Newest 00z/12z NBM run whose probabilistic file reaches day `last_day` (they post a few hours after the run)."""
    t = now.replace(minute=0, second=0, microsecond=0)
    t -= timedelta(hours=t.hour % 12)
    for _ in range(4):
        if get(QMD.format(d=t.strftime('%Y%m%d'), h=t.hour, f=24 * last_day) + '.idx'):
            return t
        t -= timedelta(hours=12)
    return None


def fetch_qmd_window(cycle, grid, d0, d1):
    """10th/50th/90th percentile of NBM liquid precipitation (mm) over days d0-d1 after the run, or None."""
    want = lambda p: RANGE_PCT.get(p[6]) if p[3] == 'APCP' and p[4] == 'surface' and p[5] == f'{d0}-{d1} day acc fcst' else None
    blobs = fetch_fields(QMD.format(d=cycle.strftime('%Y%m%d'), h=cycle.hour, f=24 * d1), want)
    if not blobs or set(blobs) != set(RANGE_PCT.values()):
        return None
    return {k: grid.read(b) for k, b in blobs.items()}


def nbm_snow(v, dT, tc=None):
    """NBM snow inches at the place: its own ASNOW at the grid cell, shifted by what our snow-ratio curve says
    the cooler (or warmer) temperature at the place's real elevation changes."""
    mm, t, w, asn = v
    t = t if tc is None else tc
    adj = snow_arr(mm, t + dT, w)
    if asn is None:
        return adj
    return np.where(np.isnan(asn), adj, np.maximum(0, asn + adj - snow_arr(mm, t, w)))


def snow_arr(mm, tc, wind):
    """liquid mm -> snow inches, vectorised over points (NaN where inputs are missing)."""
    tf = tc * 9 / 5 + 32
    r = np.interp(tf, [p[0] for p in SLR], [p[1] for p in SLR], left=SLR[0][1], right=0.0)
    r = np.where(tf >= SLR[-1][0], 0.0, r)
    r = r * (1 - np.clip((wind * 2.237 - 15) * .012, 0, .3))
    return mm / 25.4 * r


def snotel_measured(places, dates):
    """Measured snow-depth gains per SNOTEL station (NRCS, public domain), fetched here so browsers never call NRCS.
    -> {place_id: {'d': depth_in or None, 'g': [gain_in or None per date]}}; stations that fail are skipped."""
    st = [p for p in places if p['k'] == 's']
    out = {}
    fails = 0
    d0 = (date.fromisoformat(dates[0]) - timedelta(days=2)).isoformat()
    d1 = (date.fromisoformat(dates[-1])).isoformat()
    for i in range(0, len(st), 40):
        chunk = st[i:i + 40]
        url = 'https://wcc.sc.egov.usda.gov/awdbRestApi/services/v1/data'
        params = {'stationTriplets': ','.join(p['tri'] for p in chunk), 'elements': 'SNWD', 'duration': 'DAILY', 'beginDate': d0, 'endDate': d1}
        data = None
        for t in range(3):
            try:
                r = SESSION.get(url, params=params, timeout=25)
                if r.status_code == 200:
                    data = r.json()
                    break
            except (requests.RequestException, ValueError):
                pass
            time.sleep(2 * (t + 1))
        if not data:
            print('  SNOTEL batch failed', i, file=sys.stderr)
            fails += 1
            if fails >= 2 and not out:   # NRCS is down: give up quickly, the page falls back to the model
                break
            continue
        by = {p['tri']: p['id'] for p in chunk}
        for rec in data:
            pid = by.get(rec.get('stationTriplet'))
            vals = [v for blk in rec.get('data', []) for v in blk.get('values', [])]
            depth = {v['date'][:10]: v.get('value') for v in vals}
            if not depth or pid is None:
                continue
            prev = lambda d: (date.fromisoformat(d) - timedelta(days=1)).isoformat()
            g = []
            for d in dates:
                a, b = depth.get(d), depth.get(prev(d))
                g.append(None if a is None or b is None else round(max(0.0, a - b), 1))
            last = [v for v in vals if v.get('value') is not None]
            out[pid] = {'d': last[-1]['value'] if last else None, 'g': g}
    print('SNOTEL stations with data:', len(out), 'of', len(st))
    return out


def snotel_water(stations, d0, d1):
    """Daily measured water gain per SNOTEL station (USDA NRCS AWDB, public domain).
    -> {place_id: {date: inches}}. NRCS daily values are end-of-day readings, so day d's gain is v(d) - v(d-1).
    The gauge (PREC) and the snow pillow (WTEQ) both measure water; gauges miss some snow in wind and pillows
    lag, so a day counts the larger of the two."""
    out, fails = {}, 0
    for i in range(0, len(stations), 40):
        chunk = stations[i:i + 40]
        params = {'stationTriplets': ','.join(p['tri'] for p in chunk), 'elements': 'PREC,WTEQ', 'duration': 'DAILY',
                  'beginDate': d0, 'endDate': d1}
        data = None
        for t in range(3):
            try:
                r = SESSION.get('https://wcc.sc.egov.usda.gov/awdbRestApi/services/v1/data', params=params, timeout=25)
                if r.status_code == 200:
                    data = r.json()
                    break
            except (requests.RequestException, ValueError):
                pass
            time.sleep(2 * (t + 1))
        if not data:
            fails += 1
            print('  SNOTEL water batch failed', i, file=sys.stderr)
            if fails >= 2 and not out:
                break
            continue
        by = {p['tri']: p['id'] for p in chunk}
        for rec in data:
            pid = by.get(rec.get('stationTriplet'))
            if pid is None:
                continue
            ser = {}
            for blk in rec.get('data', []):
                code = (blk.get('stationElement') or {}).get('elementCode')
                ser[code] = {v['date'][:10]: v['value'] for v in blk.get('values', []) if v.get('value') is not None}
            gains = {}
            for d in sorted(set(ser.get('PREC', {})) | set(ser.get('WTEQ', {}))):
                prev = (date.fromisoformat(d) - timedelta(days=1)).isoformat()
                g = []
                for code, top in (('PREC', 4.0), ('WTEQ', 4.0)):
                    a, b = ser.get(code, {}).get(prev), ser.get(code, {}).get(d)
                    if a is not None and b is not None and -0.3 <= b - a <= top:   # resets and bad readings drop out
                        g.append(max(0.0, b - a))
                if g:
                    gains[d] = max(g)
            if gains:
                out[pid] = gains
    print('SNOTEL water: stations with data', len(out), 'of', len(stations))
    return out


def measured_water_factors(places, pastw, local_date):
    """-> {place index: {local date: factor}} scaling each past day's model snow by measured / model water at the
    place's SNOTEL station over that day and its neighbours (a 3-day window, so a storm the model timed a few hours
    off still lines up). Places with no station close enough, and days the station has not reported yet, keep 1."""
    st = [i for i, p in enumerate(places) if p['k'] == 's' and p.get('tri')]
    if not st or not pastw:
        return {}
    days = sorted({local_date(places[i]['tz'], e) for i in st for e in pastw})
    d0 = (date.fromisoformat(days[0]) - timedelta(days=1)).isoformat()
    meas = snotel_water([places[i] for i in st], d0, days[-1])
    # model water per station and local day
    model = {}
    for i in st:
        m = model.setdefault(i, {})
        for e, arr in pastw.items():
            v = arr[i]
            if not np.isnan(v):
                d = local_date(places[i]['tz'], e)
                m[d] = m.get(d, 0.0) + float(v)
    dbg = os.environ.get('PAST_FACTORS_OUT')
    if dbg:   # preview only: what the station measured and what the model had, Utah stations
        json.dump({places[i]['id']: {'meas': meas.get(places[i]['id'], {}), 'model': {d: round(v, 3) for d, v in model[i].items()}}
                   for i in st if places[i].get('st') == 'UT'}, open(dbg + '.debug.json', 'w'))
    fac = {}
    for i in st:
        pid = places[i]['id']
        if pid not in meas:
            continue
        g, m, f = meas[pid], model[i], {}
        for d in days:
            if d not in g or d not in m:
                continue
            win = [(date.fromisoformat(d) + timedelta(days=k)).isoformat() for k in (-1, 0, 1)]
            win = [x for x in win if x in g and x in m]
            M, W = sum(g[x] for x in win), sum(m[x] for x in win)
            if W >= PC_MIN_MODEL_IN:
                # gauges and pillows catch less than falls in wind, so a low reading only pulls a day down a little,
                # unless the station saw almost nothing (a storm the model had that did not come)
                lo = PC_MISS if M < 0.05 else PC_CLIP[0]
                f[d] = min(PC_CLIP[1], max(lo, M / W))
        if f:
            fac[i] = f
    # each place takes the best nearby station that reported: distance plus 1 km per 100 m of height difference
    sla = np.radians([places[i]['la'] for i in fac]); slo = np.radians([places[i]['lo'] for i in fac])
    se = np.array([(places[i]['e'] or 0) / 3.28084 for i in fac]); sid = list(fac)
    out = {}
    for j, p in enumerate(places):
        if not sid or p['e'] is None:
            continue
        la, lo = math.radians(p['la']), math.radians(p['lo'])
        dist = 6371 * np.arccos(np.clip(np.sin(la) * np.sin(sla) + np.cos(la) * np.cos(sla) * np.cos(slo - lo), -1, 1))
        dz = np.abs(se - p['e'] / 3.28084)
        score = np.where((dist <= PC_RADIUS_KM) & (dz <= PC_MAX_DZ_M), dist + dz / 100, np.inf)
        k = int(np.argmin(score))
        if np.isfinite(score[k]):
            out[j] = fac[sid[k]]
    print('measured-water correction: places with a station', len(out), 'of', len(places))
    return out


def main():
    places = json.load(open(os.path.join(HERE, 'places.json')))['places']
    n = len(places)
    now = datetime.now(timezone.utc)
    nbm_c = latest_cycle(NBM, NBM_MAX, now)
    gfs_c = latest_cycle(GFS, GFS_MAX, now)
    print('NBM cycle', nbm_c, 'GFS cycle', gfs_c, 'places', n)
    pts = [{'la': p['la'], 'lo': p['lo']} for p in places]
    nbm_grid, gfs_grid = Grid(pts), Grid(pts)

    nbm_extra = {}
    nbm = model_series(NBM, 'nbm', nbm_c, NBM_MAX, nbm_grid, extra=nbm_extra)
    gfs = model_series(GFS, 'gfs', gfs_c, GFS_MAX, gfs_grid)
    ecm_c = latest_ecm_cycle(now)
    ecm_grid = Grid(pts)
    ecm = ecm_series(ecm_c, ecm_grid) if ecm_c else {}
    print('ECMWF cycle', ecm_c, 'steps', len(ecm))
    hrrr_grid = Grid(pts)
    try:
        hrrr_c = latest_cycle(HRRR, HRRR_MAX, now)
        hrrr, hrrr_h = hrrr_series(hrrr_c, hrrr_grid)
    except (SystemExit, Exception) as ex_:
        print('HRRR skipped:', repr(ex_), file=sys.stderr)
        hrrr_c, hrrr, hrrr_h = None, {}, None
    hrrr_ok = (hrrr_grid.dist < 5) if hrrr else np.zeros(n, bool)   # HRRR covers the lower 48 only
    print('HRRR cycle', hrrr_c, 'steps', len(hrrr), 'places', int(hrrr_ok.sum()))
    # NBM only counts where the nearest grid cell is close and holds data (Canada/Alaska edges do not)
    nbm_ok = (nbm_grid.dist < 6) & np.all([~np.isnan(v[0]) for v in nbm.values()], axis=0)
    print('places with NBM coverage:', int(nbm_ok.sum()), 'of', n)

    # GFS-to-NBM calibration per place, falling back to the median where there is no NBM
    a = sum(np.nan_to_num(nbm[t][0]) for t in nbm if t in gfs)
    b = sum(np.nan_to_num(gfs[t][0]) for t in gfs if t in nbm)
    with np.errstate(all='ignore'):
        scale = np.clip(a / b, 0.8, 2.0)
    scale = np.where((b > 0.5) & nbm_ok, scale, np.nan)
    scale = np.where(np.isnan(scale), 1.0, scale)   # no NBM to calibrate against (Alaska, far northern Canada): use GFS as is

    ea = sum(np.nan_to_num(nbm[t][0]) for t in nbm if t in ecm) if ecm else 0
    eb = sum(np.nan_to_num(ecm[t][0]) for t in ecm if t in nbm) if ecm else 1
    with np.errstate(all='ignore'):
        escale = np.clip(ea / eb, 0.8, 2.0) if ecm else np.ones(n)
    escale = np.where((np.asarray(eb) > 0.5) & nbm_ok, escale, 1.0) if ecm else np.ones(n)
    escale = np.where(np.isnan(escale), 1.0, escale)

    # Elevation adjustment: temperatures are shifted at 6.5 C/km for the gap between a place's real elevation and
    # the model's terrain height at its grid cell (models smooth mountains, so cells sit below the lifts).
    def cell_heights():
        cache_path = os.path.join(HERE, 'cell_elev.json')
        cache = json.load(open(cache_path)) if os.path.exists(cache_path) else {}
        import build_places
        todo = [i for i, p in enumerate(places) if p['id'] not in cache]
        def one(i):
            try:
                return i, build_places.elev_ft(float(nbm_grid.cell_lat[i]), float(nbm_grid.cell_lon[i])) / 3.28084
            except Exception:
                return i, None
        with ThreadPoolExecutor(8) as ex:
            for i, v in ex.map(one, todo):
                if v is not None:
                    cache[places[i]['id']] = round(v)
        json.dump(cache, open(cache_path, 'w'), separators=(',', ':'))
        return np.array([cache.get(p['id'], np.nan) for p in places], float)
    nbm_h = cell_heights()
    gb = fetch_fields(GFS.format(d=gfs_c.strftime('%Y%m%d'), h=gfs_c.hour, f=0), lambda p: 'h' if p[3] == 'HGT' and p[4] == 'surface' else None)
    gfs_h = gfs_grid.read(gb['h']) if gb else np.full(n, np.nan)
    ez = fetch_ecm_terrain(ecm_c) if ecm_c else None
    ecm_h = ecm_grid.read(ez) / 9.80665 if ez else np.full(n, np.nan)
    place_h = np.array([(p['e'] / 3.28084) if p['e'] is not None else np.nan for p in places], float)
    dT = lambda cell: np.where(np.isnan(place_h - cell), 0.0, np.clip(-0.0065 * (place_h - cell), -9.75, 9.75))
    # Tested on the Dec 7 Utah storm outlook: shifting ECMWF/GFS temperatures to the resort's elevation made days 11-15
    # about 3x OpenSnow's totals (Brighton 24 in vs 5 in), so only the NBM is adjusted until we have verification data.
    ELEV_ADJUST = {'nbm': True, 'ecm': False, 'gfs': False}
    zero = np.zeros(n)
    dT_nbm = dT(nbm_h) if ELEV_ADJUST['nbm'] else zero
    dT_gfs = dT(gfs_h) if ELEV_ADJUST['gfs'] else zero
    dT_ecm = dT(ecm_h) if ELEV_ADJUST['ecm'] else zero
    gap = lambda c: 'n/a' if np.all(np.isnan(place_h - c)) else int(np.nanmedian(place_h - c))
    print('median elevation gap (m): nbm', gap(nbm_h), 'gfs', gap(gfs_h), 'ecmwf', gap(ecm_h))

    # Past days: the 0-6 h window of earlier runs, stored as snow inches (hundredths) per place
    apath = os.path.join(HERE, 'analysis.json')
    analysis = json.load(open(apath)) if os.path.exists(apath) else {}
    # version 2: values read with NBM rows in the right order (Dec 2026 fix). Older caches are rebuilt.
    if analysis.pop('_v', 1) != ANALYSIS_VERSION or (analysis and len(next(iter(analysis.values()))['s']) != n):
        analysis = {}                      # places or reading changed: rebuild the cache
    start = (now - timedelta(days=PAST_DAYS)).replace(hour=0, minute=0, second=0, microsecond=0)
    want, c = [], start
    while c + timedelta(hours=6) <= nbm_c:
        if c.isoformat() not in analysis:
            want.append(c)
        c += timedelta(hours=6)
    print('analysis cycles to fetch:', len(want))

    def past_one(c):
        bn = fetch_blobs(NBM, 'nbm', c, 6, extras=False)   # past days need no weather extras
        bg = fetch_blobs(GFS, 'gfs', c, 6)
        return c, bn, bg
    with ThreadPoolExecutor(6) as ex:
        for c, bn, bg in ex.map(past_one, want):
            if not bn and not bg:
                print('  missing past cycle', c, file=sys.stderr)
                continue
            vn = decode(nbm_grid, bn, 'nbm') if bn else None
            sn = nbm_snow(vn, dT_nbm) if bn else np.full(n, np.nan)
            gm, gt, gw = decode(gfs_grid, bg, 'gfs') if bg else (None, None, None)
            sg = snow_arr(gm * scale, gt + dT_gfs, gw) if bg else np.full(n, np.nan)
            pick = nbm_ok & ~np.isnan(sn)
            use = np.where(pick, sn, sg)
            # the water this snow stands for at our own fresh-snow ratio, for the measured-water correction. NBM's
            # snowfall (ASNOW) and its liquid total (APCP) come from different blends and often disagree, so the
            # water is worked back from the snow we actually show; where it is too warm for snow, the model's liquid.
            if bn:
                rn = snow_arr(np.full(n, 25.4), vn[1] + dT_nbm, vn[2])
                wn = np.where(rn > 0.5, sn / np.maximum(rn, 0.5), vn[0] / 25.4)
            else:
                wn = np.full(n, np.nan)
            wg = gm * scale / 25.4 if bg else np.full(n, np.nan)
            water = np.where(pick, wn, wg)
            ints = lambda a, k: [None if np.isnan(x) else int(round(x * k)) for x in a]
            analysis[c.isoformat()] = {'s': ints(use, 100), 'w': ints(water, 100)}
    cutoff = (now - timedelta(days=PAST_DAYS + 3)).isoformat()
    analysis = {k: v for k, v in analysis.items() if k >= cutoff}
    json.dump({'_v': ANALYSIS_VERSION, **analysis}, open(apath, 'w'), separators=(',', ':'))

    # forecast blocks -> snow inches per place
    fblocks = {}

    def model_snow(series, end, sc, dt):
        if end not in series:
            return None
        m, t, w = series[end]
        prev = series.get(end - timedelta(hours=6))
        if prev is not None:
            t = (t + prev[1]) / 2
        return snow_arr(m * sc, t + dt, w)

    dT_gfs_near, dT_ecm_near = dT(gfs_h), dT(ecm_h)       # near term: shifted to the place's elevation, uncalibrated
    dT_hrrr = dT(hrrr_h) if hrrr_h is not None else zero

    def near_blend(end, sn):
        """NBM, GFS, HRRR and ECMWF snow for one 6 h block, weighted, using whichever models have the place."""
        parts = [(NEAR_WEIGHT['nbm'], sn)]
        for key, series, dtk in (('gfs', gfs, dT_gfs_near), ('ecm', ecm, dT_ecm_near)):
            sm = model_snow(series, end, 1.0, dtk)
            if sm is not None:
                parts.append((NEAR_WEIGHT[key], sm))
        if end in hrrr:
            mm, t = hrrr[end]
            parts.append((NEAR_WEIGHT['hrrr'], np.where(hrrr_ok, snow_arr(mm, t + dT_hrrr, zero), np.nan)))
        if len(parts) == 1:
            return None
        num = sum(w * np.nan_to_num(v) for w, v in parts)
        den = sum(w * ~np.isnan(v) for w, v in parts)
        with np.errstate(all='ignore'):
            return np.where(den > 0, num / den, np.nan)

    for end in sorted(set(nbm) | set(gfs) | set(ecm)):
        if end <= nbm_c:
            continue
        sn = nbm_snow(nbm[end], dT_nbm) if end in nbm else None
        if sn is not None and nbm[end][3] is None:
            prev = nbm.get(end - timedelta(hours=6))
            if prev is not None:
                sn = nbm_snow(nbm[end], dT_nbm, (nbm[end][1] + prev[1]) / 2)
        sx = model_snow(ecm, end, escale, dT_ecm)            # ECMWF is the second model; GFS stands in if it is missing
        if sx is None:
            sx = model_snow(gfs, end, scale, dT_gfs)
        if sn is not None and (end - nbm_c) <= timedelta(hours=NEAR_HOURS):
            near = near_blend(end, sn)
            if near is not None:
                fblocks[end] = np.where(nbm_ok & ~np.isnan(sn), near, sx if sx is not None else np.nan)
                continue
        long = (end - now).days >= 11
        have_n = sn is not None and nbm_ok
        if sn is not None and sx is not None:
            use = nbm_ok & ~np.isnan(sn)
            blend = np.where(use, (np.nan_to_num(sn) * WEIGHT['nbm'] + np.nan_to_num(sx) * WEIGHT['ecm']) / (WEIGHT['nbm'] + WEIGHT['ecm']),
                             sx * (LONG_RANGE if long else 1.0))
        elif sx is not None:
            blend = sx * (LONG_RANGE if long else 1.0)
        elif sn is not None:
            blend = np.where(nbm_ok, sn, np.nan)
        else:
            continue
        fblocks[end] = blend

    denver = ZoneInfo('America/Denver')
    today0 = now.astimezone(denver).date()
    dates = [(today0 + timedelta(days=k)).isoformat() for k in range(-15, 16)]
    di = {d: i for i, d in enumerate(dates)}
    zcache = {}

    def local_date(tz, end):
        key = (tz, end)
        if key not in zcache:
            zcache[key] = (end - timedelta(hours=3)).astimezone(ZoneInfo(tz)).date().isoformat()
        return zcache[key]

    # past 6-hour blocks from the analysis cache (kept raw on disk), scaled by measured water where a SNOTEL
    # station is close, then the big-day factor over past and future together
    past, pastw = {}, {}
    arr = lambda vals: np.array([np.nan if v is None else v / 100 for v in vals], float)
    for cs, rec in analysis.items():
        end = datetime.fromisoformat(cs) + timedelta(hours=6)
        if end <= nbm_c:
            past[end], pastw[end] = arr(rec['s']), arr(rec['w'])
    pfac = {}
    if PAST_CORRECTION:
        try:
            pfac = measured_water_factors(places, pastw, local_date)
        except Exception as e:                      # never let the check break the forecast
            print('measured-water correction skipped:', e, file=sys.stderr)
        if os.environ.get('PAST_FACTORS_OUT'):
            json.dump({places[j]['id']: {d: round(c, 2) for d, c in f.items()} for j, f in pfac.items()},
                      open(os.environ['PAST_FACTORS_OUT'], 'w'), separators=(',', ':'))
        for j, f in pfac.items():
            tz = places[j]['tz']
            for end, a in past.items():
                c = f.get(local_date(tz, end))
                if c is not None and not np.isnan(a[j]):
                    a[j] *= c
    both = compact({**past, **fblocks})
    past = {e: both[e] for e in past}
    fblocks = {e: both[e] for e in fblocks}

    out_places = {}
    for i, p in enumerate(places):
        tot = [0.0] * len(dates)
        hrs = [0] * len(dates)
        tz = p['tz']
        for end, arr in past.items():
            v = arr[i]
            if np.isnan(v):
                continue
            k = di.get(local_date(tz, end))
            if k is not None:
                tot[k] += float(v)
                hrs[k] += 6
        for end, arr in fblocks.items():
            v = arr[i]
            if np.isnan(v):
                continue
            k = di.get(local_date(tz, end))
            if k is not None:
                tot[k] += float(v)
                hrs[k] += 6
        out_places[p['id']] = [int(round(tot[k] * 10)) if hrs[k] >= 18 else None for k in range(len(dates))]

    out = {'updated': now.strftime('%Y-%m-%dT%H:%MZ'), 'nbm_cycle': nbm_c.strftime('%Y-%m-%dT%HZ'),
           'gfs_cycle': gfs_c.strftime('%Y-%m-%dT%HZ'), 'dates': dates, 'p': out_places,
           'm': snotel_measured(places, dates)}
    json.dump(out, open(os.path.join(HERE, 'forecast.json'), 'w'), separators=(',', ':'))
    print('wrote forecast.json', len(out_places), 'places', os.path.getsize(os.path.join(HERE, 'forecast.json')) // 1024, 'KB')

    write_weather(places, now, nbm_c, dates[15:], nbm, gfs, ecm, nbm_extra, nbm_ok,
                  {'nbm': dT(nbm_h), 'ecm': dT(ecm_h), 'gfs': dT(gfs_h)})
    write_hourly(places, now, nbm_c, hourly_series(nbm_c, nbm_grid), fblocks, nbm_ok, dT(nbm_h))
    try:   # the map is extra: a failure here must never stop the forecast from publishing
        write_snowmap(nbm_grid, places, nbm_c)
    except Exception as e:
        print(f'snow map skipped: {e!r}', file=sys.stderr)
    try:   # the range is extra: a failure here must never stop the forecast from publishing
        write_ranges(places, now, nbm_c, nbm, fblocks, past, nbm_ok, dT_nbm, Grid(pts))
    except Exception as e:
        print(f'ranges.json skipped: {e!r}', file=sys.stderr)
        json.dump({'updated': now.strftime('%Y-%m-%dT%H:%MZ'), 'windows': [], 'p': {}}, open(os.path.join(HERE, 'ranges.json'), 'w'))


def write_hourly(places, now, nbm_c, hrs, fblocks, nbm_ok, dT):
    """hourly/<id>.json: the next ~3 days in hourly steps (3-hour steps after 48 h, where the NBM switches to
    3-hourly files), for places the NBM covers.

    Snow per step is our blended 6-hour snow (the same numbers as the daily totals) spread over the block in
    proportion to the NBM's precipitation, so the steps always add up to the days. After 48 h the 1-hour
    precipitation at the end of each 3-hour step stands in for that step. Temperature is shifted to the place's
    elevation (6.5 C/km). Wind and gusts are 10 m mph; snow level is in hundreds of feet.
    JSON: {t0: start of the first step (UTC), tz, h: step lengths in hours, s: snow (hundredths of an inch),
    t: temperature F, w: wind mph, g: gust mph, l: snow level (100s of ft)}; values are at the end of each step."""
    outdir = os.path.join(HERE, 'hourly')
    os.makedirs(outdir, exist_ok=True)
    for f in os.listdir(outdir):
        if f.endswith('.json'):
            os.remove(os.path.join(outdir, f))
    start = now.replace(minute=0, second=0, microsecond=0)
    steps = []                     # (end time, hours, weight hours used for the spread)
    snow = {}
    for e in sorted(fblocks):
        if all(e - timedelta(hours=k) in hrs for k in range(6)):
            ends, dur = [e - timedelta(hours=5 - k) for k in range(6)], 1
        elif e in hrs and e - timedelta(hours=3) in hrs:
            ends, dur = [e - timedelta(hours=3), e], 3
        else:
            break                  # keep the steps contiguous
        mm = [np.nan_to_num(hrs[t]['apcp']) for t in ends]
        tot = sum(mm)
        for t, m in zip(ends, mm):
            share = np.where(tot > 0.1, m / np.where(tot > 0.1, tot, 1), 1 / len(ends))
            snow[t] = np.nan_to_num(fblocks[e]) * share
            steps.append((t, dur))
    steps = [(t, d) for t, d in steps if t - timedelta(hours=d) >= start]
    if not steps:
        print('hourly: nothing to write')
        return
    n = len(places)
    times = [t for t, _ in steps]
    def col(fn):
        return np.array([fn(hrs[t]) for t in times])   # steps x places
    tf = col(lambda h: (h['tmp'] - 273.15 + dT) * 9 / 5 + 32)
    wi = col(lambda h: h['wind'] * 2.237)
    gu = col(lambda h: h['gust'] * 2.237 if 'gust' in h else np.full(n, np.nan))
    sl = col(lambda h: h['snowlvl'] / 0.3048 / 100 if 'snowlvl' in h else np.full(n, np.nan))
    sn = np.array([snow[t] for t in times]) * 100   # hundredths of an inch
    ints = lambda a: [None if np.isnan(x) else int(round(x)) for x in a]
    t0 = (steps[0][0] - timedelta(hours=steps[0][1])).strftime('%Y-%m-%dT%H:%MZ')
    hs = [d for _, d in steps]
    count = 0
    for i, p in enumerate(places):
        if not nbm_ok[i]:
            continue
        rec = {'t0': t0, 'tz': p['tz'], 'h': hs, 's': ints(sn[:, i]), 't': ints(tf[:, i]), 'w': ints(wi[:, i]),
               'g': ints(gu[:, i]), 'l': [None if x is None or x < 0 else x for x in ints(sl[:, i])]}
        json.dump(rec, open(os.path.join(outdir, p['id'] + '.json'), 'w'), separators=(',', ':'))
        count += 1
    print('wrote hourly files:', count, 'steps:', len(steps), 'hours:', sum(hs))


def write_weather(places, now, nbm_c, fdates, nbm, gfs, ecm, nbm_extra, nbm_ok, dT):
    """weather.json: daily high/low temperature, wind, gust, snow level and snow ratio for each forecast day.

    Display only: nothing here changes the snow amounts in forecast.json. Same sources and licenses as above
    (NBM and GFS public domain, ECMWF open data CC BY 4.0). Days 1-11 come from the NBM where it covers the place,
    later days from ECMWF (GFS if ECMWF is missing). Temperatures from every model are shifted to the place's
    elevation at 6.5 C/km, since people want the temperature at the lifts, not at the smoothed model cell.
    Highs and lows come from 6-hourly values, so they are approximate. Snow level and ratio are NBM only and are
    averaged over the hours with precipitation, weighted by the amount; days with almost none get no value."""
    n, nd = len(places), len(fdates)
    fi = {d: i for i, d in enumerate(fdates)}
    hi, lo, wmax, gmax = (np.full((n, nd), np.nan) for _ in range(4))
    cnt = np.zeros((n, nd))
    slw, sls, rw, rs = (np.zeros((n, nd)) for _ in range(4))
    ew, es = np.zeros((n, nd)), np.zeros((n, nd))   # our own ratio estimate (SLR curve), weighted by liquid
    tzs = [p['tz'] for p in places]
    cache = {}

    def day_index(end):
        ks = []
        for tz in tzs:
            key = (tz, end)
            if key not in cache:
                cache[key] = fi.get(end.astimezone(ZoneInfo(tz)).date().isoformat(), -1)
            ks.append(cache[key])
        return np.array(ks)

    for end in sorted(set(nbm) | set(ecm) | set(gfs)):
        if end <= nbm_c or end < now:
            continue
        t = w = q = None
        for src, series in (('gfs', gfs), ('ecm', ecm), ('nbm', nbm)):   # later sources win where they have data
            if end not in series:
                continue
            tt, ww = series[end][1] + dT[src], series[end][2]
            ok = ~np.isnan(tt) & (nbm_ok if src == 'nbm' else True)
            t = np.where(ok, tt, np.nan if t is None else t)
            w = np.where(ok, ww, np.nan if w is None else w)
            qq = np.nan_to_num(series[end][0])
            q = np.where(ok, qq, 0.0 if q is None else q)
        if t is None:
            continue
        ks = day_index(end)
        rows = np.where(ks >= 0)[0]
        if not len(rows):
            continue
        cols = ks[rows]
        tf, mph = t[rows] * 9 / 5 + 32, w[rows] * 2.237
        hi[rows, cols] = np.fmax(hi[rows, cols], tf)
        lo[rows, cols] = np.fmin(lo[rows, cols], tf)
        cnt[rows, cols] += ~np.isnan(tf)
        wmax[rows, cols] = np.fmax(wmax[rows, cols], mph)
        er = slr_curve(tf, mph)   # our measured Utah curve; weight wet hours most, dry ones a little
        eg = ~np.isnan(er)
        ewt = np.where(eg, q[rows] + 0.05, 0.0)
        ew[rows, cols] += ewt
        es[rows, cols] += np.where(eg, ewt * np.nan_to_num(er), 0.0)
        ex = nbm_extra.get(end)
        if ex and end in nbm:
            use = nbm_ok[rows]
            if 'gust' in ex:
                g = np.where(use, ex['gust'][rows] * 2.237, np.nan)
                gmax[rows, cols] = np.fmax(gmax[rows, cols], g)
            mm = np.where(use, np.nan_to_num(nbm[end][0][rows]), 0.0)   # 6-hour liquid ending at this time
            for key, wsum, vsum in (('snowlvl', slw, sls), ('slr', rw, rs)):
                if key in ex:
                    v = ex[key][rows]
                    good = (mm > 0) & ~np.isnan(v) & (v >= 0)
                    wsum[rows, cols] += np.where(good, mm, 0.0)
                    vsum[rows, cols] += np.where(good, mm * np.nan_to_num(v), 0.0)
    with np.errstate(all='ignore'):
        sl = np.where(slw >= 1.0, sls / slw / 0.3048 / 100, np.nan)   # hundreds of feet
        r = np.where(rw >= 1.0, rs / rw, np.nan)
        re = np.where(ew > 0, es / ew, np.nan)
    hi[cnt < 2] = np.nan     # one reading (late today, or the last day) is not a high and a low
    lo[cnt < 2] = np.nan

    def ints(a):
        return [None if np.isnan(x) else int(round(x)) for x in a]
    out = {'updated': now.strftime('%Y-%m-%dT%H:%MZ'), 'dates': fdates,
           'keys': ['high_f', 'low_f', 'wind_mph', 'gust_mph', 'snow_level_100ft', 'snow_ratio', 'snow_ratio_est'],
           'p': {p['id']: [ints(hi[i]), ints(lo[i]), ints(wmax[i]), ints(gmax[i]), ints(sl[i]), ints(r[i]), ints(re[i])]
                 for i, p in enumerate(places)}}
    path = os.path.join(HERE, 'weather.json')
    json.dump(out, open(path, 'w'), separators=(',', ':'))
    print('wrote weather.json', os.path.getsize(path) // 1024, 'KB')


RANGE_DAYS = 3        # each range window is 72 hours
RANGE_WINDOWS = 2     # two back-to-back windows: about the next 3 days, then the 3 after


def write_ranges(places, now, nbm_c, nbm, fblocks, past, nbm_ok, dTn, grid):
    """ranges.json: low / likely / high snowfall for two 72-hour windows at each place with NBM coverage.

    Likely is our usual blended forecast summed over the window. Low and high take their spread from the NBM's own
    10th, 50th and 90th percentile of liquid precipitation for the window: low = likely x p10/p50 and
    high = likely x p90/p50. Where the NBM median is dry (under 1 mm), low is 0 and high is the 90th percentile
    turned into snow with our temperature-based snow ratio at the place's elevation.
    Values are tenths of an inch, [low, likely, high] per window, null where a window is incomplete.
    """
    qc = latest_qmd_cycle(now, RANGE_DAYS * (RANGE_WINDOWS + 1))
    path = os.path.join(HERE, 'ranges.json')
    if qc is None:
        print('no NBM probabilistic run found: ranges.json has no windows', file=sys.stderr)
        json.dump({'updated': now.strftime('%Y-%m-%dT%H:%MZ'), 'windows': [], 'p': {}}, open(path, 'w'))
        return
    # windows start on a whole day after the probabilistic run, whichever is closest to our forecast run
    j = max(0, int(round((nbm_c - qc).total_seconds() / 86400)))
    n = len(places)
    wins, cols = [], []
    for w in range(RANGE_WINDOWS):
        d0 = j + w * RANGE_DAYS
        d1 = d0 + RANGE_DAYS
        a, b = qc + timedelta(days=d0), qc + timedelta(days=d1)
        q = fetch_qmd_window(qc, grid, d0, d1)
        if q is None:
            print(f'  missing NBM percentiles for days {d0}-{d1}', file=sys.stderr)
            continue
        ends = [a + timedelta(hours=6 * k) for k in range(1, 4 * RANGE_DAYS + 1)]
        ours, have = np.zeros(n), np.zeros(n)
        for e in ends:
            if e <= nbm_c:              # already happened: what the newest runs analysed
                arr = past.get(e, np.full(n, np.nan))
            else:
                arr = fblocks.get(e, np.full(n, np.nan))
            ok = ~np.isnan(arr)
            ours += np.where(ok, arr, 0)
            have += ok
        steps = [e for e in ends if e in nbm]
        if not steps:
            continue
        mm = sum(np.nan_to_num(nbm[e][0]) for e in steps)
        sn = sum(np.nan_to_num(snow_arr(nbm[e][0], nbm[e][1] + dTn, nbm[e][2])) for e in steps)
        unit = sum(np.nan_to_num(snow_arr(np.ones(n), nbm[e][1] + dTn, nbm[e][2])) for e in steps) / len(steps)
        with np.errstate(all='ignore'):
            r = np.where(mm >= 2, sn / mm, unit)              # snow inches per mm of liquid, our ratio curve
            wet = q['md'] >= 1
            lo = np.where(wet, ours * q['lo'] / q['md'], 0.0)
            hi = np.where(wet, ours * q['hi'] / q['md'], np.maximum(ours, q['hi'] * r))
        valid = nbm_ok & (have == len(ends)) & ~np.isnan(q['lo']) & ~np.isnan(q['hi']) & ~np.isnan(q['md'])
        wins.append({'start': a.strftime('%Y-%m-%dT%HZ'), 'end': b.strftime('%Y-%m-%dT%HZ')})
        cols.append((valid, lo, ours, hi))
    out = {}
    for i, pl in enumerate(places):
        row = [[int(round(lo[i] * 10)), int(round(md[i] * 10)), int(round(hi[i] * 10))] if valid[i] else None
               for valid, lo, md, hi in cols]
        if any(row):
            out[pl['id']] = row
    json.dump({'updated': now.strftime('%Y-%m-%dT%H:%MZ'), 'qmd_cycle': qc.strftime('%Y-%m-%dT%HZ'),
               'windows': wins, 'p': out}, open(path, 'w'), separators=(',', ':'))
    print('wrote ranges.json', len(out), 'places', len(wins), 'windows', 'from NBM run', qc.strftime('%Y-%m-%d %HZ'))


if __name__ == '__main__':
    main()
