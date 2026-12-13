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
b0 = (date.fromisoformat(days[0]) - timedelta(days=1)).isoformat()
for i in range(0, len(st), 40):
    chunk = st[i:i + 40]
    params = {'stationTriplets': ','.join(p['tri'] for p in chunk), 'elements': 'WTEQ,PREC,SNWD', 'duration': 'DAILY',
              'beginDate': b0, 'endDate': today.isoformat()}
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

def gains(series, d_list, neg_ok=False):
    """daily increases: value(d+1 midnight) - value(d midnight) is what fell on day d (SNOTEL daily = midnight reading)."""
    out = {}
    for d in d_list:
        nxt = (date.fromisoformat(d) + timedelta(days=1)).isoformat()
        a, b = series.get(d), series.get(nxt)
        out[d] = None if a is None or b is None else (b - a if neg_ok else max(0.0, b - a))
    return out

rows = []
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
os.makedirs(os.path.join(HERE, 'study'), exist_ok=True)
open(os.path.join(HERE, 'study', 'bias_check.md'), 'w').write('\n'.join(out) + '\n')
print('\n'.join(out))
