"""Bias check: our model's past snowfall at SNOTEL stations vs what the stations measured.

Our past days (analysis.json, the 0-6 h NBM window of each run, snow in hundredths of an inch per place) are compared at
the SNOTEL stations' own points with the stations' measured snow water (WTEQ), precipitation gauge (PREC) and snow
depth (SNWD) over the last 14 complete days. SNOTEL data: USDA NRCS, public domain. Writes study/bias_check.md.
Nothing here changes the forecast or the site.
"""
import json, os, sys, time, gzip, glob, statistics as stt
from datetime import datetime, timedelta, date
from zoneinfo import ZoneInfo
import requests

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DAYS = 14
places = json.load(open(os.path.join(HERE, 'places.json')))['places']
an = json.load(open(os.path.join(HERE, 'analysis.json')))
an.pop('_v', None)
idx = {p['id']: i for i, p in enumerate(places)}
st = [p for p in places if p['k'] == 's']
today = datetime.now(ZoneInfo('America/Denver')).date()
days = [(today - timedelta(days=k)).isoformat() for k in range(DAYS, 0, -1)]   # 14 complete days before today
dset = set(days)

# our past snow per station and local day
ours = {p['id']: {d: 0.0 for d in days} for p in st}
cover = {d: 0 for d in days}
for cs, vals in an.items():
    end = datetime.fromisoformat(cs) + timedelta(hours=6)
    for p in st:
        d = (end - timedelta(minutes=1)).astimezone(ZoneInfo(p['tz'])).date().isoformat()
        if d in dset:
            v = vals[idx[p['id']]]
            if v is not None:
                ours[p['id']][d] += v / 100
    dd = (end - timedelta(minutes=1)).astimezone(ZoneInfo('America/Denver')).date().isoformat()
    if dd in cover:
        cover[dd] += 1

# forecasts made at the start of each day (log/), for day 0 and day 1 at the stations
logs = {}
for f in sorted(glob.glob(os.path.join(HERE, 'log', '*.json.gz'))):
    rec = json.load(gzip.open(f))
    logs[os.path.basename(f)[:10]] = rec

# measured
S = requests.Session()
meas = {}
b0 = (date.fromisoformat(days[0]) - timedelta(days=2)).isoformat()
for i in range(0, len(st), 40):
    chunk = st[i:i + 40]
    params = {'stationTriplets': ','.join(p['tri'] for p in chunk), 'elements': 'WTEQ,PREC,SNWD', 'duration': 'DAILY',
              'beginDate': b0, 'endDate': (today + timedelta(days=1)).isoformat()}
    data = None
    for t in range(4):
        try:
            r = S.get('https://wcc.sc.egov.usda.gov/awdbRestApi/services/v1/data', params=params, timeout=60)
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

# Which day does a daily value belong to? Read hourly values for a few stations and compare.
hour_lines = []
try:
    tris = [p['tri'] for p in st if p['n'] in ('Snowbird', 'Brighton', 'Ben Lomond Peak', 'Farmington')]
    r = S.get('https://wcc.sc.egov.usda.gov/awdbRestApi/services/v1/data', params={'stationTriplets': ','.join(tris), 'elements': 'WTEQ,SNWD',
              'duration': 'HOURLY', 'beginDate': (today - timedelta(days=4)).isoformat() + ' 00:00', 'endDate': today.isoformat() + ' 23:00'}, timeout=90)
    hd = r.json() if r.status_code == 200 else []
    rd = S.get('https://wcc.sc.egov.usda.gov/awdbRestApi/services/v1/data', params={'stationTriplets': ','.join(tris), 'elements': 'WTEQ,SNWD',
              'duration': 'DAILY', 'beginDate': (today - timedelta(days=4)).isoformat(), 'endDate': today.isoformat()}, timeout=90)
    dd = rd.json() if rd.status_code == 200 else []
    for rec in hd:
        for blk in rec.get('data', []):
            el = blk['stationElement']['elementCode']
            vals = [(v['date'], v.get('value')) for v in blk.get('values', [])]
            hour_lines.append(f"{rec['stationTriplet']} {el} hourly (local standard time): " + ', '.join(f'{d[5:16]}={v}' for d, v in vals if d[11:13] in ('00', '06', '12', '18')))
    for rec in dd:
        for blk in rec.get('data', []):
            el = blk['stationElement']['elementCode']
            hour_lines.append(f"{rec['stationTriplet']} {el} DAILY: " + ', '.join(f"{v['date'][5:10]}={v.get('value')}" for v in blk.get('values', [])))
except Exception as e:
    hour_lines.append('hourly check failed: ' + repr(e))

def gains(series, d_list, neg_ok=False):
    """daily increases: NRCS daily values are the midnight reading at the END of the day they are dated (checked against
    the hourly values), so what fell on day d is value(d) - value(d-1)."""
    out = {}
    for d in d_list:
        prv = (date.fromisoformat(d) - timedelta(days=1)).isoformat()
        a, b = series.get(prv), series.get(d)
        out[d] = None if a is None or b is None else (b - a if neg_ok else max(0.0, b - a))
    return out

rows = []
sdays = []
for p in st:
    m = meas.get(p['id'])
    if not m or 'WTEQ' not in m:
        continue
    w = gains(m['WTEQ'], days); pr = gains(m.get('PREC', {}), days); sd = gains(m.get('SNWD', {}), days)
    ok = [d for d in days if w[d] is not None]
    if len(ok) < DAYS - 2:
        continue
    W = sum(w[d] for d in ok)
    P = sum(pr[d] for d in ok if pr.get(d) is not None) if m.get('PREC') else None
    D = sum(sd[d] for d in ok if sd.get(d) is not None) if m.get('SNWD') else None
    O = sum(ours[p['id']][d] for d in ok)
    # wet days only: days the station gained at least 0.1" of water
    wet = [d for d in ok if w[d] >= 0.1]
    Ow = sum(ours[p['id']][d] for d in wet); Ww = sum(w[d] for d in wet)
    rows.append(dict(id=p['id'], n=p['n'], st=p['st'], e=p['e'], O=O, W=W, P=P, D=D, Ow=Ow, Ww=Ww))
    for d in ok:
        dg = sd.get(d) if m.get('SNWD') else None
        pg = pr.get(d) if m.get('PREC') else None
        sdays.append(dict(st=p['st'], e=p['e'], o=ours[p['id']][d], w=w[d], p=pg, dd=dg, la=p['la'], lo=p['lo']))

def med(xs):
    xs = [x for x in xs if x is not None]
    return round(stt.median(xs), 1) if xs else None

out = [f'# Bias check: our past snow vs SNOTEL, {days[0]} to {days[-1]}', '',
       f'Analysis blocks per day (4 expected): {cover}', '',
       'Ours = our model\'s past snowfall at the station point (inches). SWE = measured snow water gain (inches). '
       'PREC = gauge precipitation (inches). Depth = sum of daily depth gains (inches, understates snowfall as it settles). '
       'Ours/SWE is the snow ratio our numbers imply against the measured water; typical new-snow ratios in the West are about 10 to 15. '
       'Ours/Depth above about 1.2 is normal because depth settles.', '']
good = [r for r in rows if r['W'] >= 1.0]
out.append(f'Stations with data: {len(rows)}; with at least 1" of SWE gain: {len(good)}')
out.append('')
out.append('| Group | Stations | Median Ours/SWE | Median Ours/PREC | Median Ours/Depth | Sum Ours | Sum SWE | Sum PREC |')
out.append('|---|---|---|---|---|---|---|---|')
groups = {'All West': good}
for s in sorted({r['st'] for r in good}):
    groups[s] = [r for r in good if r['st'] == s]
groups['UT Wasatch (lat 40.4-41.4, lon -112 to -111.4)'] = [r for r in good if r['st'] == 'UT' and 40.4 <= next(p for p in places if p['id']==r['id'])['la'] <= 41.4 and -112 <= next(p for p in places if p['id']==r['id'])['lo'] <= -111.4]
for g, rs in groups.items():
    if not rs: continue
    out.append(f"| {g} | {len(rs)} | {med([r['O']/r['W'] for r in rs])} | {med([r['O']/r['P'] for r in rs if r['P']])} | "
               f"{med([r['O']/r['D'] for r in rs if r['D']])} | {sum(r['O'] for r in rs):.0f} | {sum(r['W'] for r in rs):.1f} | {sum(r['P'] or 0 for r in rs):.1f} |")
out.append('')
out.append('## Utah stations')
out.append('| Station | Elev ft | Ours | SWE | PREC | Depth gains | Ours/SWE |')
out.append('|---|---|---|---|---|---|---|')
for r in sorted([r for r in rows if r['st'] == 'UT'], key=lambda r: -r['W']):
    out.append(f"| {r['n']} | {r['e']} | {r['O']:.1f} | {r['W']:.1f} | {'' if r['P'] is None else f'{r[chr(80)]:.1f}'} | {'' if r['D'] is None else f'{r[chr(68)]:.1f}'} | {'' if r['W'] < 0.3 else round(r['O']/r['W'],1)} |")

# station-days: is the shortfall on big days, small days, low or high stations?
def binrep(title, sel):
    out.append(''); out.append('## ' + title)
    out.append('Snow-only days: station gained water and the gauge agrees (PREC within 30% of SWE), so rain is unlikely.')
    out.append('| Measured SWE that day | Station-days | Sum ours | Sum SWE | Sum depth gain | Ours/SWE | Depth/SWE | Ours/Depth |')
    out.append('|---|---|---|---|---|---|---|---|')
    for lo_, hi_ in ((0.1, 0.3), (0.3, 0.6), (0.6, 1.0), (1.0, 9)):
        xs = [x for x in sel if lo_ <= x['w'] < hi_ and x['p'] is not None and abs(x['p'] - x['w']) <= 0.3 * x['w'] + 0.05 and x['dd'] is not None]
        if not xs: continue
        O_, W_, D_ = sum(x['o'] for x in xs), sum(x['w'] for x in xs), sum(max(0, x['dd']) for x in xs)
        out.append(f"| {lo_}-{hi_} in | {len(xs)} | {O_:.0f} | {W_:.1f} | {D_:.0f} | {O_/W_:.1f} | {D_/W_:.1f} | {O_/D_ if D_ else 0:.2f} |")
    out.append('| By elevation (all sizes) | | | | | | | |')
    for lo_, hi_ in ((0, 7000), (7000, 8500), (8500, 9500), (9500, 20000)):
        xs = [x for x in sel if lo_ <= x['e'] < hi_ and x['w'] >= 0.1 and x['p'] is not None and abs(x['p'] - x['w']) <= 0.3 * x['w'] + 0.05 and x['dd'] is not None]
        if not xs: continue
        O_, W_, D_ = sum(x['o'] for x in xs), sum(x['w'] for x in xs), sum(max(0, x['dd']) for x in xs)
        out.append(f"| {lo_}-{hi_} ft | {len(xs)} | {O_:.0f} | {W_:.1f} | {D_:.0f} | {O_/W_:.1f} | {D_/W_:.1f} | {O_/D_ if D_ else 0:.2f} |")
    zs = [x for x in sel if x['w'] < 0.05 and x['p'] is not None and x['p'] < 0.05]
    out.append(f"Dry days (no water gained, gauge dry): {len(zs)} station-days, our snow on them {sum(x['o'] for x in zs):.0f} in total.")
# timing: does our snow line up with the measured gains on the same day, or a day earlier or later?
out.append(''); out.append('## Timing check')
out.append('Measured gain on day d is value(d) - value(d-1): NRCS daily values are end-of-day readings. Lag +1 compares our day d with the gain on day d+1.')
out.append('| Region | Lag (days) | Correlation ours vs SWE gain | Correlation ours vs depth gain |')
out.append('|---|---|---|---|')
def corr(a, b):
    n = len(a)
    if n < 10: return float('nan')
    ma, mb = sum(a) / n, sum(b) / n
    va = sum((x - ma) ** 2 for x in a); vb = sum((y - mb) ** 2 for y in b)
    return sum((x - ma) * (y - mb) for x, y in zip(a, b)) / ((va * vb) ** .5) if va and vb else float('nan')
for reg, sts in (('Utah', ('UT',)), ('Colorado', ('CO',)), ('Wyoming', ('WY',)), ('Idaho+Montana', ('ID', 'MT'))):
    for lag in (-2, -1, 0, 1, 2):
        A, B, A2, B2 = [], [], [], []
        for p in st:
            if p['st'] not in sts: continue
            m = meas.get(p['id'])
            if not m or 'WTEQ' not in m: continue
            for d in days:
                n2 = (date.fromisoformat(d) + timedelta(days=lag)).isoformat()
                d2 = (date.fromisoformat(n2) - timedelta(days=1)).isoformat()
                a, b = m['WTEQ'].get(d2), m['WTEQ'].get(n2)
                if a is not None and b is not None:
                    A.append(ours[p['id']][d]); B.append(max(0, b - a))
                sa, sb = m.get('SNWD', {}).get(d2), m.get('SNWD', {}).get(n2)
                if sa is not None and sb is not None:
                    A2.append(ours[p['id']][d]); B2.append(max(0, sb - sa))
        out.append(f'| {reg} | {lag:+d} | {corr(A, B):.2f} | {corr(A2, B2):.2f} |')
out.append(''); out.append('## Utah by date (sum over Utah stations)')
out.append('| Date | Ours (in) | SWE gain on that date (in) | Depth gain on that date (in) |'); out.append('|---|---|---|---|')
for d in days:
    O_ = W_ = D_ = 0.0
    for p in st:
        if p['st'] != 'UT': continue
        m = meas.get(p['id'])
        if not m or 'WTEQ' not in m: continue
        g = gains(m['WTEQ'], [d])[d]; gd = gains(m.get('SNWD', {}), [d])[d]
        if g is None: continue
        O_ += ours[p['id']][d]; W_ += g; D_ += gd or 0
    out.append(f'| {d} | {O_:.0f} | {W_:.1f} | {D_:.0f} |')

binrep('Utah station-days', [x for x in sdays if x['st'] == 'UT'])
binrep('Wasatch station-days', [x for x in sdays if x['st'] == 'UT' and 40.4 <= x['la'] <= 41.4 and -112 <= x['lo'] <= -111.4])
binrep('Colorado station-days', [x for x in sdays if x['st'] == 'CO'])
binrep('Wyoming station-days', [x for x in sdays if x['st'] == 'WY'])
binrep('Idaho and Montana station-days', [x for x in sdays if x['st'] in ('ID', 'MT')])

out.append(''); out.append('## Hourly vs daily values (which day a daily value belongs to)')
out.extend('- ' + l for l in hour_lines)

# near-term: day-0 and day-1 forecasts from the log against measured SWE at the stations
out.append('')
out.append('## Forecasts from the log (made at the start of the day) vs measured SWE')
for ld, rec in logs.items():
    for k in (0, 1):
        if k >= len(rec['dates']): continue
        d = rec['dates'][k]
        fs, ws, n = 0.0, 0.0, 0
        for p in st:
            v = rec['p'].get(p['id']); m = meas.get(p['id'])
            if not v or v[k] is None or not m or 'WTEQ' not in m: continue
            g = gains(m['WTEQ'], [d])[d]
            if g is None: continue
            fs += v[k] / 10; ws += g; n += 1
        if n:
            out.append(f'- Log {ld}, day {k} ({d}): {n} stations, forecast snow {fs:.0f}", measured SWE gain {ws:.1f}" -> implied ratio {fs / ws if ws else float("nan"):.1f}')

# Water check: is the shortfall in the model's water (NBM precipitation) or in its snow ratio? NBM 0-6 h precipitation and
# snowfall at each station's grid cell, fetched from NOAA's NBM on AWS (public domain) by the same reader as the forecast
# and saved to study/nbm_station_6h.json (the fetch is local because it needs no NRCS data).
wpath = os.path.join(HERE, 'study', 'nbm_station_6h.json')
if os.path.exists(wpath):
    W6 = json.load(open(wpath))
    wi = {pid: k for k, pid in enumerate(W6['ids'])}
    COMPACT = [[7.3, 1.0], [10.4, 0.89], [13.6, 0.83], [17.6, 0.77], [23.5, 0.76]]
    def cfac(x):
        if x <= COMPACT[0][0]: return 1.0
        for (a, fa), (b, fb) in zip(COMPACT, COMPACT[1:]):
            if x <= b: return fa + (fb - fa) * (x - a) / (b - a)
        return COMPACT[-1][1]
    nw = {p['id']: {d: [0.0, 0.0] for d in days} for p in st}   # [water in, NBM snow in]
    for cs, rec in W6['cycles'].items():
        end = datetime.fromisoformat(cs) + timedelta(hours=6)
        for p in st:
            k = wi.get(p['id'])
            if k is None: continue
            d = (end - timedelta(minutes=1)).astimezone(ZoneInfo(p['tz'])).date().isoformat()
            if d in dset:
                a, b = rec['apcp_mm'][k], rec['asnow_in'][k]
                if a is not None: nw[p['id']][d][0] += a / 25.4
                if b is not None: nw[p['id']][d][1] += b
    xs = []
    for p in st:
        m = meas.get(p['id'])
        if not m or 'WTEQ' not in m or p['id'] not in wi: continue
        w = gains(m['WTEQ'], days); pr = gains(m.get('PREC', {}), days); sd = gains(m.get('SNWD', {}), days)
        for d in days:
            if w[d] is None: continue
            o = ours[p['id']][d]
            xs.append(dict(st=p['st'], la=p['la'], lo=p['lo'], e=p['e'], w=w[d], p=pr.get(d), dd=sd.get(d), o=o, oc=o * cfac(o),
                           nw=nw[p['id']][d][0], ns=nw[p['id']][d][1]))
    out.append(''); out.append('## Water check: model water vs measured water')
    out.append('Snow-only station-days (water gained, gauge within 30% of it). NBM water = NBM 0-6 h precipitation summed over the day. '
               'NBM snow = NBM\'s own snowfall. Ours = our past snow as stored (before the big-day factor); Ours shown = after it, as the site shows it.')
    out.append('| Group | Station-days | Measured water | NBM water | NBM/measured water | NBM snow / NBM water | Ours / NBM water | Ours / measured water | Ours shown / measured water | Depth gain / measured water |')
    out.append('|---|---|---|---|---|---|---|---|---|---|')
    def wrow(name, sel):
        sel = [x for x in sel if x['w'] >= 0.1 and x['p'] is not None and abs(x['p'] - x['w']) <= 0.3 * x['w'] + 0.05]
        if not sel: return
        W_ = sum(x['w'] for x in sel); N_ = sum(x['nw'] for x in sel); NS = sum(x['ns'] for x in sel); O_ = sum(x['o'] for x in sel); OC = sum(x['oc'] for x in sel)
        D_ = sum(max(0, x['dd']) for x in sel if x['dd'] is not None)
        out.append(f"| {name} | {len(sel)} | {W_:.1f} | {N_:.1f} | {N_/W_:.2f} | {NS/N_ if N_ else 0:.1f} | {O_/N_ if N_ else 0:.1f} | {O_/W_:.1f} | {OC/W_:.1f} | {D_/W_:.1f} |")
    wasatch = lambda x: x['st'] == 'UT' and 40.4 <= x['la'] <= 41.4 and -112 <= x['lo'] <= -111.4
    for name, f in (('All West', lambda x: True), ('Utah', lambda x: x['st'] == 'UT'), ('Wasatch', wasatch), ('Colorado', lambda x: x['st'] == 'CO'),
                    ('Wyoming', lambda x: x['st'] == 'WY'), ('Idaho+Montana', lambda x: x['st'] in ('ID', 'MT')), ('California+Nevada', lambda x: x['st'] in ('CA', 'NV')),
                    ('Oregon+Washington', lambda x: x['st'] in ('OR', 'WA'))):
        wrow(name, [x for x in xs if f(x)])
    out.append('| Utah by measured water that day | | | | | | | | | |')
    for lo_, hi_ in ((0.1, 0.3), (0.3, 0.6), (0.6, 1.0), (1.0, 9)):
        wrow(f'Utah {lo_}-{hi_} in', [x for x in xs if x['st'] == 'UT' and lo_ <= x['w'] < hi_])
    out.append('| West by measured water that day | | | | | | | | | |')
    for lo_, hi_ in ((0.1, 0.3), (0.3, 0.6), (0.6, 1.0), (1.0, 9)):
        wrow(f'West {lo_}-{hi_} in', [x for x in xs if lo_ <= x['w'] < hi_])
    out.append('| Utah by elevation | | | | | | | | | |')
    for lo_, hi_ in ((0, 8000), (8000, 9000), (9000, 20000)):
        wrow(f'Utah {lo_}-{hi_} ft', [x for x in xs if x['st'] == 'UT' and lo_ <= (x['e'] or 0) < hi_])
os.makedirs(os.path.join(HERE, 'study'), exist_ok=True)
open(os.path.join(HERE, 'study', 'bias_check.md'), 'w').write('\n'.join(out) + '\n')
print('\n'.join(out))
