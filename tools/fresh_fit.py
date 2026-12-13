"""Fresh-snow calibration: how much snow should our NBM-based numbers show, judged by measured snow water?

For each SNOTEL station and day we take the snow water the station measured (WTEQ gain; USDA NRCS, public domain) and turn
it into fresh snow with our own snow-to-liquid curve (fitted on NOAA COOP 24-hour snow boards, see study/RATIO_STUDY.md)
at the day's NBM temperature shifted to the station's elevation, then apply the same big-day factor the site uses. That is
what a 24-hour snow board would show if the model had the water exactly right. We compare it with our snow from the NBM
0-6 h window (NOAA National Blend of Models on AWS, public domain; study/nbm_station_6h*.json.gz, fetched with the
forecast's own reader). Fit: one factor per region on winter 2025-26 (Dec-Mar), tested on winter 2024-25 and on Nov 29 - Dec 12 2026.
Writes study/fresh_fit.md and study/fresh_fit.json. Nothing here changes the forecast or the site.
"""
import json, os, sys, time, gzip
from datetime import datetime, timedelta, date
from zoneinfo import ZoneInfo
import requests

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SLR = [[0, 13], [6, 14.2], [10, 14.3], [14, 14.2], [18, 13.3], [22, 12.3], [26, 11.5], [30, 10.3], [32, 8], [35, 0]]
COMPACT = [[7.3, 1.0], [10.4, 0.89], [13.6, 0.83], [17.6, 0.77], [23.5, 0.76]]
REGIONS = {'Utah': ('UT',), 'Colorado': ('CO',), 'Wyoming': ('WY',), 'Idaho+Montana': ('ID', 'MT'), 'California+Nevada': ('CA', 'NV'),
           'Oregon+Washington': ('OR', 'WA'), 'Arizona+New Mexico': ('AZ', 'NM')}


def interp(x, tab):
    if x <= tab[0][0]:
        return tab[0][1]
    for (a, fa), (b, fb) in zip(tab, tab[1:]):
        if x <= b:
            return fa + (fb - fa) * (x - a) / (b - a)
    return tab[-1][1]


def ratio(tf, mph):
    r = 0.0 if tf >= SLR[-1][0] else interp(tf, SLR)
    return r * (1 - min(.3, max(0, mph - 15) * .012))


def snow(mm, tc, ms):   # build_forecast.snow_arr for one value
    return mm / 25.4 * ratio(tc * 9 / 5 + 32, ms * 2.237)


places = json.load(open(os.path.join(HERE, 'places.json')))['places']
st = {p['id']: p for p in places if p['k'] == 's'}
cell = json.load(open(os.path.join(HERE, 'cell_elev.json')))


def station_days(path):
    """-> {station: {local date: dict(raw=our snow, w6=[(snow, temp C, wind, mm)])}} from a 0-6 h NBM file."""
    W = json.load(gzip.open(path) if path.endswith('.gz') else open(path))
    ids = W['ids']
    out = {}
    for cs, rec in W['cycles'].items():
        end = datetime.fromisoformat(cs) + timedelta(hours=6)
        for k, pid in enumerate(ids):
            p = st.get(pid)
            if p is None or W['dist_km'][k] > 6:
                continue
            mm, asn, t, w = rec['apcp_mm'][k], rec['asnow_in'][k], rec['t_c'][k], rec['w_ms'][k]
            if mm is None or t is None:
                continue
            w = w or 0.0
            ch = cell.get(pid)
            dT = 0.0 if ch is None or p['e'] is None else max(-9.75, min(9.75, -0.0065 * (p['e'] / 3.28084 - ch)))
            adj = snow(mm, t + dT, w)
            raw = adj if asn is None else max(0.0, asn + adj - snow(mm, t, w))   # build_forecast.nbm_snow
            d = (end - timedelta(minutes=1)).astimezone(ZoneInfo(p['tz'])).date().isoformat()
            x = out.setdefault(pid, {}).setdefault(d, {'raw': 0.0, 'b': [], 'n': 0})
            x['raw'] += raw
            x['b'].append((raw, t + dT, w, mm))
            x['n'] += 1
    return out


S = requests.Session()


def measured(ids, d0, d1):
    meas = {}
    ids = list(ids)
    for i in range(0, len(ids), 40):
        chunk = [st[x] for x in ids[i:i + 40]]
        params = {'stationTriplets': ','.join(p['tri'] for p in chunk), 'elements': 'WTEQ,PREC,SNWD', 'duration': 'DAILY', 'beginDate': d0, 'endDate': d1}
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
            if not pid:
                continue
            m = meas.setdefault(pid, {})
            for blk in rec.get('data', []):
                el = blk.get('stationElement', {}).get('elementCode')
                m[el] = {v['date'][:10]: v.get('value') for v in blk.get('values', []) if v.get('value') is not None}
    return meas


def gain(series, d):   # NRCS daily values are end-of-day readings
    a, b = series.get((date.fromisoformat(d) - timedelta(days=1)).isoformat()), series.get(d)
    return None if a is None or b is None else b - a


def rows(path, d0, d1):
    sd = station_days(path)
    meas = measured(sd.keys(), d0, d1)
    out = []
    for pid, days in sd.items():
        m = meas.get(pid)
        if not m or 'WTEQ' not in m:
            continue
        for d, x in days.items():
            if x['n'] < 4 or not (d0 < d <= d1):
                continue
            w = gain(m['WTEQ'], d); pr = gain(m.get('PREC', {}), d) if m.get('PREC') else None; dd = gain(m.get('SNWD', {}), d) if m.get('SNWD') else None
            if w is None or pr is None:
                continue
            # snow-only days: the pillow gained water and the gauge agrees within 30% (rain and drifting fail this)
            snow_day = w >= 0.1 and abs(pr - w) <= 0.3 * w + 0.05
            dry_day = w < 0.05 and pr < 0.05
            if not (snow_day or dry_day):
                continue
            # the day's temperature and wind, weighted by when the model made its precipitation
            tot = sum(b[3] for b in x['b'])
            wt = [b[3] / tot for b in x['b']] if tot > 0 else [1 / len(x['b'])] * len(x['b'])
            tc = sum(a * b[1] for a, b in zip(wt, x['b'])); ws = sum(a * b[2] for a, b in zip(wt, x['b']))
            board = w * ratio(tc * 9 / 5 + 32, ws * 2.237) if snow_day else 0.0
            out.append(dict(id=pid, st=st[pid]['st'], e=st[pid]['e'], d=d, w=w if snow_day else 0.0, raw=x['raw'], board=board * interp(board, COMPACT),
                            dd=dd, snow_day=snow_day))
    return out


def shown(raw, f):
    s = raw * f
    return s * interp(s, COMPACT)


def fit(rs):
    """one factor F so that our snow, scaled by F and then given the big-day factor, adds up to the boards on snow days."""
    rs = [r for r in rs if r['snow_day']]
    B = sum(r['board'] for r in rs)
    if B <= 0 or not rs:
        return None
    f = 1.0
    for _ in range(40):
        O = sum(shown(r['raw'], f) for r in rs)
        f *= B / O if O > 0 else 1
    return f


def score(rs, f):
    sn = [r for r in rs if r['snow_day']]
    dry = [r for r in rs if not r['snow_day']]
    B = sum(r['board'] for r in sn); W = sum(r['w'] for r in sn)
    O = sum(shown(r['raw'], f) for r in sn)
    D = sum(max(0, r['dd']) for r in sn if r['dd'] is not None)
    big = [r for r in sn if r['w'] >= 1.0]
    Bb = sum(r['board'] for r in big); Ob = sum(shown(r['raw'], f) for r in big)
    small = [r for r in sn if r['w'] < 0.3]
    Bs = sum(r['board'] for r in small); Os = sum(shown(r['raw'], f) for r in small)
    import statistics as stt
    err = [abs(shown(r['raw'], f) - r['board']) for r in sn]
    return dict(days=len(sn), board=B, ours=O, pct=100 * (O / B - 1) if B else 0, ratio=O / W if W else 0, depth=D / W if W else 0,
                big_pct=100 * (Ob / Bb - 1) if Bb else 0, small_pct=100 * (Os / Bs - 1) if Bs else 0,
                mae=sum(err) / len(err) if err else 0, dry=sum(shown(r['raw'], f) for r in dry) / max(1, len(dry)))


train = rows(os.path.join(HERE, 'study', 'nbm_station_6h_2526.json.gz'), '2025-12-01', '2026-03-31')
test = rows(os.path.join(HERE, 'study', 'nbm_station_6h.json'), '2026-11-29', '2026-12-12')
test2 = rows(os.path.join(HERE, 'study', 'nbm_station_6h_2425.json.gz'), '2024-12-01', '2025-03-31')
print('train rows', len(train), 'test rows', len(test), 'test2 rows', len(test2))
res = {}
lines = ['# Fresh-snow calibration', '',
         'Target: what a 24-hour snow board would show from the water the SNOTEL station measured (our COOP-board ratio curve at the '
         'NBM temperature shifted to the station elevation, then the site\'s big-day factor). Ours: our snow from the NBM 0-6 h window, '
         'as the site shows it. Snow days: water gained and the gauge agrees within 30%. Factor fitted on winter 2025-26 (Dec-Mar), '
         'tested on Nov 29 - Dec 12 2026, which the fit never saw.', '',
         '| Region | Factor | Train days | Train before | Train after | Test days | Test before | Test after | Test ratio before | Test ratio after | Test big days before | Test big days after | Test MAE before | Test MAE after |',
         '|---|---|---|---|---|---|---|---|---|---|---|---|---|---|']
for name, sts in list(REGIONS.items()) + [('All West', None)]:
    tr = [r for r in train if sts is None or r['st'] in sts]
    te = [r for r in test if sts is None or r['st'] in sts]
    f = fit(tr)
    if f is None:
        continue
    res[name] = {'states': sts, 'factor': round(f, 3)}
    a0, a1, b0, b1 = score(tr, 1.0), score(tr, f), score(te, 1.0), score(te, f)
    res[name].update(train_before=a0, train_after=a1, test_before=b0, test_after=b1)
    lines.append(f"| {name} | {f:.2f} | {a0['days']} | {a0['pct']:+.0f}% | {a1['pct']:+.0f}% | {b0['days']} | {b0['pct']:+.0f}% | {b1['pct']:+.0f}% | "
                 f"{b0['ratio']:.1f} | {b1['ratio']:.1f} | {b0['big_pct']:+.0f}% | {b1['big_pct']:+.0f}% | {b0['mae']:.2f} | {b1['mae']:.2f} |")
lines += ['', 'Before/after = our snow on snow days against the board target, as a percent (0% is right on). Ratio = our snow per inch of '
          'measured water (fresh 24-hour boards in Utah average about 11-13). Big days = days with 1" of water or more. MAE = mean absolute '
          'error per station-day, inches. Depth gain per inch of water on the test days, for comparison (settled snow): ' +
          ', '.join(f"{k} {v['test_before']['depth']:.1f}" for k, v in res.items())]
lines += ['', '## Second test: winter 2024-25 (Dec-Mar), also never seen by the fit']
lines.append('| Region | Days | Before | After | Ratio before | Ratio after | Big days before | Big days after | MAE before | MAE after |')
lines.append('|---|---|---|---|---|---|---|---|---|---|')
for name, v in res.items():
    sts = v['states']
    te = [r for r in test2 if sts is None or r['st'] in sts]
    if not te: continue
    c0, c1 = score(te, 1.0), score(te, v['factor'])
    v.update(test2_before=c0, test2_after=c1)
    lines.append(f"| {name} | {c0['days']} | {c0['pct']:+.0f}% | {c1['pct']:+.0f}% | {c0['ratio']:.1f} | {c1['ratio']:.1f} | {c0['big_pct']:+.0f}% | {c1['big_pct']:+.0f}% | {c0['mae']:.2f} | {c1['mae']:.2f} |")
lines += ['', '## Winter 2025-26 by month, Utah']
lines.append('| Month | Days | Before | After |'); lines.append('|---|---|---|---|')
fu = res.get('Utah', {}).get('factor', 1)
for mth in ('2025-12', '2026-01', '2026-02', '2026-03'):
    rs = [r for r in train if r['st'] == 'UT' and r['d'].startswith(mth)]
    if rs:
        a0, a1 = score(rs, 1.0), score(rs, fu)
        lines.append(f"| {mth} | {a0['days']} | {a0['pct']:+.0f}% | {a1['pct']:+.0f}% |")
lines += ['', '## Utah by elevation, winter 2025-26']
lines.append('| Elevation | Days | Before | After |'); lines.append('|---|---|---|---|')
for lo, hi in ((0, 8000), (8000, 9000), (9000, 20000)):
    rs = [r for r in train if r['st'] == 'UT' and lo <= (r['e'] or 0) < hi]
    if rs:
        a0, a1 = score(rs, 1.0), score(rs, fu)
        lines.append(f"| {lo}-{hi} ft | {a0['days']} | {a0['pct']:+.0f}% | {a1['pct']:+.0f}% |")
lines += ['', '## Utah by day size, winter 2025-26 (measured water that day)']
lines.append('| Water | Days | Before | After |'); lines.append('|---|---|---|---|')
for lo, hi in ((0.1, 0.3), (0.3, 0.6), (0.6, 1.0), (1.0, 9)):
    rs = [r for r in train if r['st'] == 'UT' and r['snow_day'] and lo <= r['w'] < hi]
    if rs:
        a0, a1 = score(rs, 1.0), score(rs, fu)
        lines.append(f"| {lo}-{hi} in | {a0['days']} | {a0['pct']:+.0f}% | {a1['pct']:+.0f}% |")
lines += ['', f"Snow on dry days (per station-day, Utah, test): before {res.get('Utah', {}).get('test_before', {}).get('dry', 0):.2f} in, after {res.get('Utah', {}).get('test_after', {}).get('dry', 0):.2f} in."]
os.makedirs(os.path.join(HERE, 'study'), exist_ok=True)
open(os.path.join(HERE, 'study', 'fresh_fit.md'), 'w').write('\n'.join(lines) + '\n')
json.dump(res, open(os.path.join(HERE, 'study', 'fresh_fit.json'), 'w'), indent=1)
print('\n'.join(lines))
