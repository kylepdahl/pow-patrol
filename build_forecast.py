#!/usr/bin/env python3
"""Build forecast.json for Pow Patrol from free, commercially usable sources.

  NBM (NOAA National Blend of Models)  public domain  -> days 1-11
  GFS (NOAA)                           public domain  -> days 1-16, calibrated to NBM
Both come from NOAA's open data on AWS. Only the few GRIB fields we need are downloaded
(byte ranges taken from each file's .idx), then read at the grid point nearest each location.

Past days use the 0-6 h forecast window of earlier NBM runs (the model's own analysis of
what just fell), kept in analysis.json so each run only fetches new cycles.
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
GFS = 'https://noaa-gfs-bdp-pds.s3.amazonaws.com/gfs.{d}/{h:02d}/atmos/gfs.t{h:02d}z.pgrb2.0p25.f{f:03d}'
NBM_MAX, GFS_MAX = 264, 384
PAST_DAYS = 16
WEIGHT = {'nbm': 3.0, 'gfs': 1.0}   # blend weights where both models exist
LONG_RANGE = 0.8                     # days 12-15 are low-skill: shrink toward zero
SESSION = requests.Session()

# Snow-to-liquid ratio by 2 m temperature (F), with a wind cut. Hand-set for Rocky Mountain snow.
SLR = [[0, 13], [10, 16], [18, 18], [24, 15], [28, 12], [32, 8], [35, 0]]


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
            return None
        out[key] = r.content
    return out


class Grid:
    """Nearest-grid-point lookup (KD-tree), built once per grid from the first message read."""
    def __init__(self, points):
        self.points = points
        self.idx = None
        self.dist = None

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
        return self.idx

    def read(self, blob):
        gid = eccodes.codes_new_from_message(blob)
        try:
            idx = self.index(gid)
            vals = eccodes.codes_get_values(gid)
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


NEED = {'nbm': {'apcp', 'tmp', 'wind'}, 'gfs': {'apcp', 'tmp', 'u', 'v'}}


def fetch_blobs(urlfmt, kind, cycle, f):
    url = urlfmt.format(d=cycle.strftime('%Y%m%d'), h=cycle.hour, f=f)
    blobs = fetch_fields(url, want_nbm if kind == 'nbm' else want_gfs)
    return blobs if blobs and NEED[kind] <= set(blobs) else None


def latest_cycle(urlfmt, maxf, now):
    t = now.replace(minute=0, second=0, microsecond=0)
    t -= timedelta(hours=t.hour % 6)
    for _ in range(8):
        if get(urlfmt.format(d=t.strftime('%Y%m%d'), h=t.hour, f=maxf) + '.idx'):
            return t
        t -= timedelta(hours=6)
    raise SystemExit('no complete cycle found for ' + urlfmt)


def model_series(urlfmt, kind, cycle, maxf, grid, workers=8):
    """valid_end -> decoded arrays, for one model run, 6-hourly."""
    fh = list(range(6, maxf + 1, 6))
    first = fetch_blobs(urlfmt, kind, cycle, fh[0])
    res = {fh[0]: decode(grid, first, kind)}          # first one sets up the grid index
    with ThreadPoolExecutor(workers) as ex:
        for f, blobs in zip(fh[1:], ex.map(lambda f: fetch_blobs(urlfmt, kind, cycle, f), fh[1:])):
            if blobs:
                res[f] = decode(grid, blobs, kind)
            else:
                print(f'  missing {kind} f{f:03d}', file=sys.stderr)
    return {cycle + timedelta(hours=f): v for f, v in sorted(res.items())}


def nbm_snow(v, tc=None):
    """NBM snow inches: its own ASNOW where present, else our temperature/wind ratio."""
    mm, t, w, asn = v
    calc = snow_arr(mm, t if tc is None else tc, w)
    return calc if asn is None else np.where(np.isnan(asn), calc, asn)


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


def main():
    places = json.load(open(os.path.join(HERE, 'places.json')))['places']
    n = len(places)
    now = datetime.now(timezone.utc)
    nbm_c = latest_cycle(NBM, NBM_MAX, now)
    gfs_c = latest_cycle(GFS, GFS_MAX, now)
    print('NBM cycle', nbm_c, 'GFS cycle', gfs_c, 'places', n)
    pts = [{'la': p['la'], 'lo': p['lo']} for p in places]
    nbm_grid, gfs_grid = Grid(pts), Grid(pts)

    nbm = model_series(NBM, 'nbm', nbm_c, NBM_MAX, nbm_grid)
    gfs = model_series(GFS, 'gfs', gfs_c, GFS_MAX, gfs_grid)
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

    # Past days: the 0-6 h window of earlier runs, stored as snow inches (hundredths) per place
    apath = os.path.join(HERE, 'analysis.json')
    analysis = json.load(open(apath)) if os.path.exists(apath) else {}
    if analysis and len(next(iter(analysis.values()))) != n:
        analysis = {}                      # places changed: rebuild the cache
    start = (now - timedelta(days=PAST_DAYS)).replace(hour=0, minute=0, second=0, microsecond=0)
    want, c = [], start
    while c + timedelta(hours=6) <= nbm_c:
        if c.isoformat() not in analysis:
            want.append(c)
        c += timedelta(hours=6)
    print('analysis cycles to fetch:', len(want))

    def past_one(c):
        bn = fetch_blobs(NBM, 'nbm', c, 6)
        bg = fetch_blobs(GFS, 'gfs', c, 6)
        return c, bn, bg
    with ThreadPoolExecutor(6) as ex:
        for c, bn, bg in ex.map(past_one, want):
            if not bn and not bg:
                print('  missing past cycle', c, file=sys.stderr)
                continue
            sn = nbm_snow(decode(nbm_grid, bn, 'nbm')) if bn else np.full(n, np.nan)
            sg = snow_arr(decode(gfs_grid, bg, 'gfs')[0] * scale, *decode(gfs_grid, bg, 'gfs')[1:]) if bg else np.full(n, np.nan)
            use = np.where(nbm_ok & ~np.isnan(sn), sn, sg)
            analysis[c.isoformat()] = [None if np.isnan(x) else int(round(x * 100)) for x in use]
    cutoff = (now - timedelta(days=PAST_DAYS + 3)).isoformat()
    analysis = {k: v for k, v in analysis.items() if k >= cutoff}
    json.dump(analysis, open(apath, 'w'), separators=(',', ':'))

    # forecast blocks -> snow inches per place
    fblocks = {}
    for end in sorted(set(nbm) | set(gfs)):
        if end <= nbm_c:
            continue
        sn = nbm_snow(nbm[end]) if end in nbm else None
        sg = None
        if end in gfs:
            m, t, w = gfs[end]
            prev = gfs.get(end - timedelta(hours=6))
            if prev is not None:
                t = (t + prev[1]) / 2
            sg = snow_arr(m * scale, t, w)
        if sn is not None:
            prev = nbm.get(end - timedelta(hours=6))
            if prev is not None and nbm[end][3] is None:
                sn = nbm_snow(nbm[end], (nbm[end][1] + prev[1]) / 2)
        long = (end - now).days >= 11
        if sn is not None and sg is not None:
            blend = (np.where(nbm_ok & ~np.isnan(sn), sn * WEIGHT['nbm'], 0) + np.nan_to_num(sg) * WEIGHT['gfs']) / \
                    np.where(nbm_ok & ~np.isnan(sn), WEIGHT['nbm'] + WEIGHT['gfs'], WEIGHT['gfs'])
        elif sg is not None:
            blend = sg * (LONG_RANGE if long else 1.0)
        else:
            blend = np.where(nbm_ok, sn, np.nan)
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

    out_places = {}
    for i, p in enumerate(places):
        tot = [0.0] * len(dates)
        hrs = [0] * len(dates)
        tz = p['tz']
        for cs, vals in analysis.items():
            end = datetime.fromisoformat(cs) + timedelta(hours=6)
            if end > nbm_c or vals[i] is None:
                continue
            k = di.get(local_date(tz, end))
            if k is not None:
                tot[k] += vals[i] / 100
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


if __name__ == '__main__':
    main()
