"""Upper-mountain water check: does the NOAA blend (NBM) miss water where a place sits above its model grid cell?

The NBM works on a 2.5 km grid, so its terrain is smoothed and a summit or a high bowl sits above the cell's height. Our
forecast already shifts temperature for that gap, but not the amount of water. Here we compare, for every SNOTEL station
and winter, the precipitation its gauge measured (PREC, USDA NRCS, public domain) with the NBM 0-6 h precipitation at the
station (NOAA, public domain; study/nbm_station_6h*.json.gz) and ask how the ratio changes with the station's height
above its model cell (cell heights: AWS Terrain Tiles, open data, in cell_elev.json). Fit one slope per region on winter
2025-26 (Dec-Mar), test it on winter 2024-25, then show what it would mean for each ski area's own point.
Writes study/elev_fit.md and study/elev_fit.json. Nothing here changes the forecast or the site.
"""
import json, os, sys, time, gzip, math
from datetime import datetime, timedelta, date
from zoneinfo import ZoneInfo
import requests

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
REGIONS = {'Utah': ('UT',), 'Colorado': ('CO',), 'Wyoming': ('WY',), 'Idaho+Montana': ('ID', 'MT'), 'California+Nevada': ('CA', 'NV'),
           'Oregon+Washington': ('OR', 'WA'), 'Arizona+New Mexico': ('AZ', 'NM')}
places = json.load(open(os.path.join(HERE, 'places.json')))['places']
st = {p['id']: p for p in places if p['k'] == 's'}
cell = json.load(open(os.path.join(HERE, 'cell_elev.json')))
region_of = {s: r for r, ss in REGIONS.items() for s in ss}


def gap_m(p):
    ch = cell.get(p['id'])
    return None if ch is None or p['e'] is None else p['e'] / 3.28084 - ch


def nbm_days(path):
    """-> {station: {local date: [mm per 6 h block]}}"""
    W = json.load(gzip.open(path) if path.endswith('.gz') else open(path))
    out = {}
    for cs, rec in W['cycles'].items():
        end = datetime.fromisoformat(cs) + timedelta(hours=6)
        for k, pid in enumerate(W['ids']):
            p = st.get(pid)
            if p is None or W['dist_km'][k] > 6 or rec['apcp_mm'][k] is None:
                continue
            d = (end - timedelta(minutes=1)).astimezone(ZoneInfo(p['tz'])).date().isoformat()
            out.setdefault(pid, {}).setdefault(d, []).append(rec['apcp_mm'][k])
    return out


S = requests.Session()


def measured(ids, d0, d1):
    meas = {}
    ids = list(ids)
    for i in range(0, len(ids), 40):
        chunk = [st[x] for x in ids[i:i + 40]]
        params = {'stationTriplets': ','.join(p['tri'] for p in chunk), 'elements': 'PREC', 'duration': 'DAILY', 'beginDate': d0, 'endDate': d1}
        data = None
        for t in range(4):
            try:
                r = S.get('https://wcc.sc.egov.usda.gov/awdbRestApi/services/v1/data', params=params, timeout=90)
                if r.status_code == 200:
                    data = r.json(); break
            except Exception:
                pass
            time.sleep(3 * (t + 1))
        if not data:
            print('batch failed', i, file=sys.stderr); continue
        by = {p['tri']: p['id'] for p in chunk}
        for rec in data:
            pid = by.get(rec.get('stationTriplet'))
            for blk in rec.get('data', []) if pid else []:
                meas[pid] = {v['date'][:10]: v.get('value') for v in blk.get('values', []) if v.get('value') is not None}
    return meas


def seasons(path, d0, d1):
    """-> list of dict(id, region, gap, nbm, meas, days): season water totals on days both have"""
    nd = nbm_days(path)
    pre = (date.fromisoformat(d0) - timedelta(days=1)).isoformat()
    meas = measured(nd.keys(), pre, d1)
    out = []
    for pid, days in nd.items():
        m, p = meas.get(pid), st[pid]
        g = gap_m(p)
        if not m or g is None or region_of.get(p['st']) is None:
            continue
        N = M = 0.0; n = 0
        for d, blocks in days.items():
            if len(blocks) < 4 or not (d0 <= d <= d1):
                continue
            a, b = m.get((date.fromisoformat(d) - timedelta(days=1)).isoformat()), m.get(d)
            if a is None or b is None:
                continue
            inc = b - a
            if inc < -0.05 or inc > 6:      # gauge reset or bad reading
                continue
            N += sum(blocks) / 25.4; M += max(0.0, inc); n += 1
        if n >= 60 and N >= 3 and M >= 3:
            out.append(dict(id=pid, name=p['n'], region=region_of[p['st']], gap=g, e=p['e'], nbm=N, meas=M, days=n))
    return out


def fit(rows):
    """weighted least squares of log(measured / NBM) on the height gap (km): -> (a, b, mean gap)"""
    w = [math.sqrt(r['nbm']) for r in rows]
    x = [r['gap'] / 1000 for r in rows]; y = [math.log(r['meas'] / r['nbm']) for r in rows]
    W = sum(w); xm = sum(a * b for a, b in zip(w, x)) / W; ym = sum(a * b for a, b in zip(w, y)) / W
    sxx = sum(a * (b - xm) ** 2 for a, b in zip(w, x)); sxy = sum(a * (b - xm) * (c - ym) for a, b, c in zip(w, x, y))
    b = sxy / sxx if sxx > 0 else 0.0
    return ym - b * xm, b, xm * 1000


def err(rows, a, b, use_slope):
    """weighted RMS error of log ratio, predicting each station from a fit made on another winter"""
    w = [math.sqrt(r['nbm']) for r in rows]
    e = [math.log(r['meas'] / r['nbm']) - (a + (b * r['gap'] / 1000 if use_slope else 0)) for r in rows]
    return math.sqrt(sum(a_ * b_ ** 2 for a_, b_ in zip(w, e)) / sum(w))


def total_err(rows, a, b, xm, use_slope):
    """season water at stations: sum(|predicted - measured|) / sum(measured), where predicted = NBM x the factor"""
    P = sum(abs(r['nbm'] * math.exp(a + (b * r['gap'] / 1000 if use_slope else b * xm / 1000)) - r['meas']) for r in rows)
    return 100 * P / sum(r['meas'] for r in rows)


train = seasons(os.path.join(HERE, 'study', 'nbm_station_6h_2526.json.gz'), '2025-12-01', '2026-03-31')
test = seasons(os.path.join(HERE, 'study', 'nbm_station_6h_2425.json.gz'), '2024-12-01', '2025-03-31')
print('stations: train', len(train), 'test', len(test))

res = {'regions': {}, 'resorts': {}}
L = ['# Upper-mountain water check', '',
     'Measured season precipitation at each SNOTEL station (gauge, Dec-Mar) against the NOAA blend\'s 0-6 h precipitation there, '
     'and how that ratio changes with the station\'s height above its 2.5 km model cell. Slope fitted on winter 2025-26, tested on 2024-25.', '',
     '| Region | Stations | Measured / NBM water | Height gap, median m | Slope, % per 100 m (2025-26) | Slope (2024-25 alone) | Station error, flat | Station error, with slope |',
     '|---|---|---|---|---|---|---|---|']
for reg in list(REGIONS) + ['All West']:
    tr = [r for r in train if reg == 'All West' or r['region'] == reg]
    te = [r for r in test if reg == 'All West' or r['region'] == reg]
    if len(tr) < 8 or len(te) < 8:
        continue
    a, b, xm = fit(tr)
    a2, b2, _ = fit(te)
    flat = total_err(te, a, b, xm, False); slope = total_err(te, a, b, xm, True)
    ratio = sum(r['meas'] for r in tr) / sum(r['nbm'] for r in tr)
    gaps = sorted(r['gap'] for r in tr)
    pct = 100 * (math.exp(b / 10) - 1)
    res['regions'][reg] = dict(a=a, b=b, mean_gap=xm, stations=len(tr), ratio=ratio, pct100=pct, pct100_test=100 * (math.exp(b2 / 10) - 1),
                               err_flat=flat, err_slope=slope)
    L.append(f'| {reg} | {len(tr)} | {ratio:.2f} | {gaps[len(gaps)//2]:.0f} | {pct:+.1f}% | {100*(math.exp(b2/10)-1):+.1f}% | {flat:.1f}% | {slope:.1f}% |')
L += ['', 'Station error: how far each station\'s 2024-25 season water lands from NBM x the 2025-26 factor, summed and divided by the '
      'measured total (lower is better). Flat uses the region\'s average factor; with slope adds the height-gap term.', '']

# what it would mean at the ski areas: extra water vs what the station average already gets
L += ['## Ski areas: height above the model cell and the water change the slope would give', '',
      '| Ski area | Point elevation, ft | Above cell, m | Change |', '|---|---|---|---|']
for p in places:
    if p['k'] != 'r' or region_of.get(p['st']) not in res['regions'] or gap_m(p) is None:
        continue
    R = res['regions'][region_of[p['st']]]
    f = math.exp(R['b'] * (gap_m(p) - R['mean_gap']) / 1000)
    res['resorts'][p['id']] = dict(name=p['n'], gap=gap_m(p), factor=f)
    if p['st'] == 'UT':
        L.append(f"| {p['n']} | {p['e']} | {gap_m(p):.0f} | {100*(f-1):+.0f}% |")
fs = sorted(v['factor'] for v in res['resorts'].values())
if fs:
    L += ['', f'All {len(fs)} ski areas in fitted regions: median change {100*(fs[len(fs)//2]-1):+.0f}%, '
          f'10th-90th percentile {100*(fs[len(fs)//10]-1):+.0f}% to {100*(fs[9*len(fs)//10]-1):+.0f}%.']
open(os.path.join(HERE, 'study', 'elev_fit.md'), 'w').write('\n'.join(L) + '\n')
json.dump(res, open(os.path.join(HERE, 'study', 'elev_fit.json'), 'w'), indent=1)
print('\n'.join(L))
