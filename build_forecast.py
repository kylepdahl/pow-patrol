#!/usr/bin/env python3
"""Build forecast.json for Western Snow from free, commercially usable sources.

  NBM (NOAA National Blend of Models)  public domain  -> days 1-11
  GFS (NOAA)                           public domain  -> days 1-16, calibrated to NBM
Both come from NOAA's open data on AWS. Only the few GRIB fields we need are downloaded
(byte ranges taken from each file's .idx), then read at the grid point nearest each location.

Past days use the 0-6 h forecast window of earlier NBM runs (the model's own analysis of
what just fell), kept in analysis.json so each run only fetches new cycles.
"""
import json, math, os, re, sys, time
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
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
    """Nearest-grid-point lookup, built once per grid from the first message read."""
    def __init__(self, points):
        self.points = points
        self.idx = None

    def index(self, gid):
        if self.idx is None:
            lat = eccodes.codes_get_array(gid, 'latitudes')
            lon = eccodes.codes_get_array(gid, 'longitudes')
            lon = np.where(lon > 180, lon - 360, lon)
            self.idx = []
            for p in self.points:
                dlat = np.radians(lat - p['lat'])
                dlon = np.radians(lon - p['lon']) * math.cos(math.radians(p['lat']))
                self.idx.append(int(np.argmin(dlat ** 2 + dlon ** 2)))
        return self.idx

    def read(self, blob):
        gid = eccodes.codes_new_from_message(blob)
        try:
            idx = self.index(gid)
            vals = eccodes.codes_get_values(gid)
            return [float(vals[i]) for i in idx]
        finally:
            eccodes.codes_release(gid)


def acc_window(p, hours):
    m = re.match(r'(\d+)-(\d+) hour acc', p[5])
    return bool(m) and int(m.group(2)) - int(m.group(1)) == hours


def want_nbm(p):
    if p[3] == 'APCP' and p[4] == 'surface' and acc_window(p, 6) and p[6] == '':
        return 'apcp'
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
    n = len(grid.points)
    apcp = grid.read(blobs['apcp'])
    tmp = grid.read(blobs['tmp'])
    if kind == 'nbm':
        wind = grid.read(blobs['wind'])
    else:
        u, v = grid.read(blobs['u']), grid.read(blobs['v'])
        wind = [math.hypot(a, b) for a, b in zip(u, v)]
    # mm of liquid, deg C, wind in m/s
    return [(apcp[i], tmp[i] - 273.15, wind[i]) for i in range(n)]


def latest_cycle(urlfmt, maxf, now):
    t = now.replace(minute=0, second=0, microsecond=0)
    t -= timedelta(hours=t.hour % 6)
    for _ in range(8):
        url = urlfmt.format(d=t.strftime('%Y%m%d'), h=t.hour, f=maxf)
        if get(url + '.idx'):
            return t
        t -= timedelta(hours=6)
    raise SystemExit('no complete cycle found for ' + urlfmt)


def model_series(urlfmt, kind, cycle, maxf, grid, workers=8):
    """6-hourly (valid_end -> [(mm, tC, wind)] per point) for one model run."""
    def one(f):
        url = urlfmt.format(d=cycle.strftime('%Y%m%d'), h=cycle.hour, f=f)
        blobs = fetch_fields(url, want_nbm if kind == 'nbm' else want_gfs)
        need = {'apcp', 'tmp', 'wind'} if kind == 'nbm' else {'apcp', 'tmp', 'u', 'v'}
        if not blobs or not need <= set(blobs):
            return f, None
        return f, blobs
    # First field establishes the grid index (single-threaded), then the rest in parallel
    fh = list(range(6, maxf + 1, 6))
    first = one(fh[0])
    res = {first[0]: decode(grid, first[1], kind)}
    with ThreadPoolExecutor(workers) as ex:
        for f, blobs in ex.map(one, fh[1:]):
            if blobs:
                res[f] = decode(grid, blobs, kind)
            else:
                print(f'  missing {kind} f{f:03d}', file=sys.stderr)
    return {cycle + timedelta(hours=f): v for f, v in sorted(res.items())}


def main():
    src = json.load(open(os.path.join(HERE, 'points_src.json')))
    groups = {}
    for key, reg in list(src['regions'].items()) + [('backcountry', src['backcountry'])]:
        for r in reg['resorts']:
            groups[(key, r['name'])] = dict(r, tz=reg['tz'])
    names = list(groups)
    points = [groups[k] for k in names]

    now = datetime.now(timezone.utc)
    nbm_c = latest_cycle(NBM, NBM_MAX, now)
    gfs_c = latest_cycle(GFS, GFS_MAX, now)
    print('NBM cycle', nbm_c, 'GFS cycle', gfs_c)
    nbm_grid, gfs_grid = Grid(points), Grid(points)

    nbm = model_series(NBM, 'nbm', nbm_c, NBM_MAX, nbm_grid)
    gfs = model_series(GFS, 'gfs', gfs_c, GFS_MAX, gfs_grid)

    # Past: 0-6 h window of earlier NBM cycles (valid end = cycle + 6 h), cached in analysis.json
    apath = os.path.join(HERE, 'analysis.json')
    analysis = json.load(open(apath)) if os.path.exists(apath) else {}
    start = (now - timedelta(days=PAST_DAYS)).replace(hour=0, minute=0, second=0, microsecond=0)
    want = []
    c = start
    while c + timedelta(hours=6) <= nbm_c:
        if c.isoformat() not in analysis:
            want.append(c)
        c += timedelta(hours=6)
    print('analysis cycles to fetch:', len(want))

    def fetch_past(c):
        url = NBM.format(d=c.strftime('%Y%m%d'), h=c.hour, f=6)
        blobs = fetch_fields(url, want_nbm)
        return c, blobs
    if want:
        # grid index comes from the forecast read above (same NBM grid)
        with ThreadPoolExecutor(8) as ex:
            for c, blobs in ex.map(fetch_past, want):
                if blobs and {'apcp', 'tmp', 'wind'} <= set(blobs):
                    analysis[c.isoformat()] = decode(nbm_grid, blobs, 'nbm')
                else:
                    print('  missing past cycle', c, file=sys.stderr)
    cutoff = (now - timedelta(days=PAST_DAYS + 3)).isoformat()
    analysis = {k: v for k, v in analysis.items() if k >= cutoff}
    json.dump(analysis, open(apath, 'w'), separators=(',', ':'))

    # GFS calibration: ratio of NBM to GFS liquid over the overlap, per point, clipped
    scale = []
    for i in range(len(points)):
        a = sum(nbm[t][i][0] for t in nbm if t in gfs and t <= nbm_c + timedelta(hours=264))
        b = sum(gfs[t][i][0] for t in gfs if t in nbm)
        scale.append(min(3.0, max(0.8, a / b)) if b > 0.5 else 1.0)

    out = {'updated': now.strftime('%Y-%m-%dT%H:%MZ'), 'nbm_cycle': nbm_c.strftime('%Y-%m-%dT%HZ'),
           'gfs_cycle': gfs_c.strftime('%Y-%m-%dT%HZ'), 'places': {}}

    def snow_in(mm, tc, wind):
        if mm is None:
            return None
        tf = tc * 9 / 5 + 32
        return mm / 25.4 * ratio(tf, wind * 2.237)

    for i, k in enumerate(names):
        p = groups[k]
        tz = ZoneInfo(p['tz'])
        today = now.astimezone(tz).date()
        days = {}
        def add(end, snow, kind):
            mid = end - timedelta(hours=3)
            d = mid.astimezone(tz).date().isoformat()
            days.setdefault(d, {'snow': 0.0, 'nbm': 0.0, 'gfs': 0.0, 'hours': 0})[kind] += snow
            days[d]['hours'] += 6 if kind in ('snow', 'obs') else 0
        past_end = nbm_c
        # past analysis
        for cs, vals in analysis.items():
            end = datetime.fromisoformat(cs) + timedelta(hours=6)
            if end > past_end:
                continue
            mm, tc, w = vals[i]
            s = snow_in(mm, tc, w)
            add(end, s, 'snow')
        # forecast blocks from the latest NBM cycle onward; blend with calibrated GFS
        ends = sorted(set(nbm) | set(gfs))
        prev_t = {}
        for end in ends:
            if end <= past_end:
                continue
            lead_nbm = end in nbm
            s_n = s_g = None
            if lead_nbm:
                mm, tc, w = nbm[end][i]
                tprev = nbm.get(end - timedelta(hours=6))
                if tprev:
                    tc = (tc + tprev[i][1]) / 2
                s_n = snow_in(mm, tc, w)
            if end in gfs:
                mm, tc, w = gfs[end][i]
                tprev = gfs.get(end - timedelta(hours=6))
                if tprev:
                    tc = (tc + tprev[i][1]) / 2
                s_g = snow_in(mm * scale[i], tc, w)
            if s_n is not None and s_g is not None:
                s = (s_n * WEIGHT['nbm'] + s_g * WEIGHT['gfs']) / (WEIGHT['nbm'] + WEIGHT['gfs'])
            elif s_n is not None:
                s = s_n
            elif s_g is not None:
                s = s_g * (LONG_RANGE if (end - now).days >= 11 else 1.0)
            else:
                continue
            add(end, s, 'snow')
            if s_n is not None:
                days[end.astimezone(tz).date().isoformat()]  # ensure exists
            # keep per-model totals for the comparison table
            mid = (end - timedelta(hours=3)).astimezone(tz).date().isoformat()
            if s_n is not None:
                days[mid]['nbm'] += s_n
            if s_g is not None:
                days[mid]['gfs'] += s_g
        rows = []
        for n in range(-15, 16):
            d = (today + timedelta(days=n)).isoformat()
            e = days.get(d)
            # a day is only reported once at least 18 of 24 hours are covered
            rows.append({'d': d, 's': round(e['snow'], 1) if e and e['hours'] >= 18 else None,
                         'nbm': round(e['nbm'], 1) if e and e['nbm'] else None,
                         'gfs': round(e['gfs'], 1) if e and e['gfs'] else None})
        out['places'][f'{k[0]}|{k[1]}'] = {'tz': p['tz'], 'days': rows}
    json.dump(out, open(os.path.join(HERE, 'forecast.json'), 'w'), separators=(',', ':'))
    print('wrote forecast.json', len(out['places']), 'places')


if __name__ == '__main__':
    main()
