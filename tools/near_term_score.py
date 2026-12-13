# Near-term blend study (Dec 2026), see study/NEAR_TERM_BLEND.md. Run: python3 tools/near_term_score.py
# Scratch files live under /tmp/rf and /tmp/ghcn (COOP station list and GHCN-Daily truth, NOAA, public domain).
"""Score day-1/day-2 snow forecasts from NBM, GFS, HRRR, ECMWF and blends against COOP snow boards. Study only."""
import sys, json, itertools
sys.path.insert(0, __import__('os').path.join(__import__('os').path.dirname(__file__), '..'))
import numpy as np
from datetime import datetime, timedelta, timezone
import build_forecast as bf
S = json.load(open('/tmp/ghcn/resort_coop.json'))
T = json.load(open('/tmp/ghcn/truth.json'))
CE = json.load(open('/tmp/rf/fc_cell_elev.json'))
TZ = {'AK': -9, 'CA': -8, 'NV': -8, 'OR': -8, 'NH': -5, 'NY': -5, 'VT': -5}
LAPSE = 6.5 / 1000 / 3.28084
models = [m for m in ('nbm', 'gfs', 'hrrr', 'ecm') if m not in sys.argv[1:] if __import__('os').path.exists(f'/tmp/rf/fc_{m}.json')]
D = {m: json.load(open(f'/tmp/rf/fc_{m}.json')) for m in models}
ids = D['nbm']['ids']; zst = np.array([S[s]['zft'] for s in ids], float)
A = lambda x: np.array([np.nan if v is None else v for v in x], float)

def blocks(m, cyc):
    """{block_end_hour: snow inches per station} at station elevation."""
    r = D[{'hrrrA': 'hrrr', 'gfs0': 'gfs', 'ecm0': 'ecm'}.get(m, m)]['cycles'].get(cyc, {}); out = {}
    if m == 'nbm':
        ce = np.array(CE['nbm'], float)
        for f, v in r.items():
            ap, asn, t, w = A(v['apcp']), A(v['asnow']) * 39.3701, A(v['tmp']) - 273.15, A(v.get('wind', [0] * len(ids)))
            dT = -(zst - ce) * LAPSE
            out[int(f)] = np.maximum(0, np.nan_to_num(asn) + bf.snow_arr(ap, t + dT, w) - bf.snow_arr(ap, t, w))
    elif m in ('gfs', 'gfs0'):
        hg = None
        for f in sorted(r, key=int):
            v = r[f]
            if 'hgt' in v: hg = A(v['hgt']) * 3.28084
            ap, t = A(v['apcp']), A(v['tmp']) - 273.15
            w = np.hypot(A(v['u']), A(v['v']))
            out[int(f)] = bf.snow_arr(ap, t - ((zst - hg) * LAPSE if m == 'gfs' else 0), w)
    elif m in ('hrrr', 'hrrrA'):
        hg = None; prev = None
        for f in sorted(r, key=int):
            v = r[f]
            if 'hgt' in v: hg = A(v['hgt']) * 3.28084
            cur = (A(v['apcp']), A(v['asnow']) * 39.3701 if 'asnow' in v else None, A(v['tmp']) - 273.15)
            if prev is not None and int(f) - prev[0] == 6:
                ap = np.clip(cur[0] - prev[1][0], 0, None)
                if m == 'hrrr':
                    out[int(f)] = bf.snow_arr(ap, cur[2] - (zst - hg) * LAPSE, np.zeros(len(ids)))
                else:
                    out[int(f)] = np.clip(cur[1] - prev[1][1], 0, None)
            prev = (int(f), cur)
    elif m in ('ecm', 'ecm0'):
        hg = None; prev = (0, np.zeros(len(ids)))
        for f in sorted(r, key=int):
            v = r[f]
            if 'hgt' in v: hg = A(v['hgt']) / 9.80665 * 3.28084
            tp = A(v['tp']) * 1000
            if hg is not None and int(f) - prev[0] == 6:
                out[int(f)] = bf.snow_arr(np.clip(tp - prev[1], 0, None), A(v['tmp']) - 273.15 - ((zst - hg) * LAPSE if m == 'ecm' else 0), np.zeros(len(ids)))
            prev = (int(f), tp)
    return out


MODELS = models + (['hrrrA'] if 'hrrr' in models else []) + ['gfs0'] + (['ecm0'] if 'ecm' in models else [])
B = {m: {c: blocks(m, c) for c in D['nbm']['cycles']} for m in MODELS}

def windows():
    """(sid index, obs inches, cycle iso, lead days, [block ends]) for every COOP day in the study winters."""
    out = []
    for i, sid in enumerate(ids):
        tz = TZ.get(S[sid]['st'], -7)
        for day, v in T.get(sid, {}).items():
            if 'SNOW' not in v: continue
            ot = str(v.get('ot') or '0700'); hh = int(ot[:2]) if len(ot) == 4 and ot.isdigit() else 7
            endu = datetime.strptime(day, '%Y%m%d').replace(tzinfo=timezone.utc) + timedelta(hours=(hh % 24) - tz)
            st = endu - timedelta(hours=24)
            for lead in (0, 1):
                C = (st - timedelta(hours=6 + 24 * lead)).replace(hour=0, minute=0, second=0)
                k = C.isoformat()
                if k not in D['nbm']['cycles']: continue
                ends = [h for h in range(12, 61, 6) if st < C + timedelta(hours=h - 3) <= endu]
                if len(ends) == 4:
                    out.append((i, v['SNOW'] / 25.4, k, lead, ends, k[:4] + ('a' if k[5:7] in ('12',) else '')))
    return out

W = windows()
def season(k): return 'w2425' if k < '2025-07' else 'w2526'
def val(m, w):
    b = B[m][w[2]]
    return sum(b[h][w[0]] for h in w[4]) if all(h in b for h in w[4]) else np.nan

rows = {}
for w in W:
    rows.setdefault((season(w[2]), w[3]), []).append((w[1], [val(m, w) for m in MODELS], w[0]))
for key in sorted(rows):
    R = rows[key]; O = np.array([r[0] for r in R]); M = np.array([r[1] for r in R])
    ok = ~np.isnan(M).any(axis=1) if key[1] == 0 else ~np.isnan(M[:, [MODELS.index(m) for m in MODELS if not m.startswith('hrrr')]]).any(axis=1)
    print('==', key, 'pairs', ok.sum(), 'obs total', round(O[ok].sum()))
    for j, m in enumerate(MODELS):
        x = M[ok, j]
        if np.isnan(x).any(): continue
        big = O[ok] >= 6; mb = x >= 6
        print(f'  {m:6s} ratio {x.sum()/O[ok].sum():4.2f} MAE {np.mean(abs(x-O[ok])):4.2f} r {np.corrcoef(x,O[ok])[0,1]:4.2f}  obs>=6 got {x[big].sum()/O[ok][big].sum():4.2f}  mod>=6 obs/mod {O[ok][mb].sum()/max(x[mb].sum(),1e-9):4.2f} hit6 {np.mean(x[big]>=4):4.2f}')
json.dump({f'{k[0]}|{k[1]}': [[r[0], [None if np.isnan(z) else round(float(z), 3) for z in r[1]], r[2]] for r in v] for k, v in rows.items()},
          open('/tmp/rf/fc_pairs.json', 'w'))
print(MODELS)
