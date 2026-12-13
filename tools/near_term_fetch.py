# Near-term blend study (Dec 2026), see study/NEAR_TERM_BLEND.md. Run: python3 tools/near_term_fetch.py {nbm|gfs|hrrr|ecm}
# Scratch files live under /tmp/rf and /tmp/ghcn (COOP station list and GHCN-Daily truth, NOAA, public domain).
"""Archived day-1/day-2 forecasts (00z runs) at mountain COOP snow boards, for scoring the blend. Study only.
Sources (all allow commercial use): NOAA NBM, GFS, HRRR (public domain, AWS Open Data); ECMWF open data (CC BY 4.0, AWS mirror)."""
import sys, json, threading
sys.path.insert(0, __import__('os').path.join(__import__('os').path.dirname(__file__), '..'))
import numpy as np, eccodes
from datetime import datetime, timedelta, timezone
from concurrent.futures import ThreadPoolExecutor
import build_forecast as bf
S = json.load(open('/tmp/ghcn/resort_coop.json'))
ids = sorted(s for s in S if S[s]['st'] != 'AK')
pts = [{'la': S[s]['la'], 'lo': S[s]['lo']} for s in ids]
model = sys.argv[1]
URL = {'nbm': bf.NBM, 'gfs': bf.GFS,
       'hrrr': 'https://noaa-hrrr-bdp-pds.s3.amazonaws.com/hrrr.{d}/conus/hrrr.t{h:02d}z.wrfsfcf{f:02d}.grib2',
       'ecm': 'https://ecmwf-forecasts.s3.eu-central-1.amazonaws.com/{d}/{h:02d}z/ifs/0p25/oper/{d}{h:02d}0000-{f}h-oper-fc.grib2'}[model]
STEPS = list(range(6, 49, 6)) if model == 'hrrr' else list(range(12, 61, 6)) if model != 'ecm' else [0] + list(range(6, 61, 6))
def w_nbm(p):
    k = bf.want_nbm(p); return k if k in ('apcp', 'asnow', 'tmp', 'wind') else None
def w_gfs(p):
    if p[3] == 'HGT' and p[4] == 'surface': return 'hgt'
    return bf.want_gfs(p)
def w_hrrr(p):
    if p[3] == 'APCP' and p[4] == 'surface' and p[5].startswith('0-'): return 'apcp'
    if p[3] == 'ASNOW' and p[4] == 'surface' and p[5].startswith('0-'): return 'asnow'
    if p[3] == 'WEASD' and p[4] == 'surface' and p[5].startswith('0-') and 'acc' in p[5]: return 'weasd'
    if p[3] == 'TMP' and p[4] == '2 m above ground': return 'tmp'
    if p[3] == 'HGT' and p[4] == 'surface': return 'hgt'
    if p[3] == 'WIND' and p[4] == '10 m above ground' and 'max' not in p[6] if len(p) > 6 else False: return 'wind'
    return None
grid = bf.Grid(pts); lock = threading.Lock()
def ecm_fetch(c, f):
    url = URL.format(d=c.strftime('%Y%m%d'), h=c.hour, f=f)
    r = bf.get(url[:-len('grib2')] + 'index')
    if not r: return None
    out = {}
    for x in r.text.splitlines():
        row = json.loads(x)
        k = {'tp': 'tp', '2t': 'tmp', 'z': 'hgt'}.get(row['param']) if row.get('levtype') == 'sfc' else None
        if k and (k != 'hgt' or f == 0):
            b = bf.get(url, headers={'Range': f"bytes={row['_offset']}-{row['_offset'] + row['_length'] - 1}"})
            if b is None: return None
            out[k] = b.content
    return out
def one(c):
    res = {}
    for f in STEPS:
        if model == 'ecm':
            bl = None
            for _ in range(4):
                bl = ecm_fetch(c, f)
                if bl: break
                __import__('time').sleep(5)
        else:
            url = URL.format(d=c.strftime('%Y%m%d'), h=c.hour, f=f)
            bl = bf.fetch_fields(url, {'nbm': w_nbm, 'gfs': w_gfs, 'hrrr': w_hrrr}[model])
        if not bl: continue
        with lock:
            res[f] = {k: [None if np.isnan(x) else round(float(x), 3) for x in grid.read(v)] for k, v in bl.items()
                      if k != 'hgt' or f == STEPS[0] or model == 'ecm'}
    return c, res
cyc = []
for a, b in (('2024-12-01', '2025-03-31'), ('2025-12-01', '2026-03-31')):
    c = datetime.fromisoformat(a).replace(tzinfo=timezone.utc)
    while c <= datetime.fromisoformat(b).replace(tzinfo=timezone.utc):
        cyc.append(c); c += timedelta(days=1)
out = {}
with ThreadPoolExecutor(2 if model == 'ecm' else 4) as ex:
    for i, (c, r) in enumerate(ex.map(one, cyc)):
        out[c.isoformat()] = r
        if i % 20 == 0: print(model, i, len(cyc), len(r), flush=True)
json.dump({'ids': ids, 'steps': STEPS, 'cell_la': [round(float(x), 4) for x in grid.cell_lat], 'cell_lo': [round(float(x), 4) for x in grid.cell_lon], 'cycles': out}, open(f'/tmp/rf/fc_{model}.json', 'w'))
print('done', model, flush=True)
