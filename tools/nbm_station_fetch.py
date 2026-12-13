"""Fetch NBM 0-6 h precipitation, snowfall, temperature and wind at every SNOTEL station for a run of cycles (NOAA NBM on AWS,
public domain), with the forecast's own reader. Used by the bias check and the fresh-snow fit; edit the dates and output path.
"""
import sys, json, os
sys.path.insert(0, '/home/claude/pow-patrol')
import numpy as np
from datetime import datetime, timedelta, timezone
from concurrent.futures import ThreadPoolExecutor
import build_forecast as bf
places = json.load(open('/home/claude/pow-patrol/places.json'))['places']
st = [p for p in places if p['k'] == 's']
grid = bf.Grid([{'la': p['la'], 'lo': p['lo']} for p in st])
c0 = datetime(2026, 11, 28, 0, tzinfo=timezone.utc)
cyc = [c0 + timedelta(hours=6*k) for k in range(int((datetime(2026,12,13,6,tzinfo=timezone.utc)-c0).total_seconds()//21600)+1)]
def one(c):
    b = bf.fetch_blobs(bf.NBM, 'nbm', c, 6, extras=False)
    return c, b
out = {}
import threading
lock = threading.Lock()
with ThreadPoolExecutor(6) as ex:
    for c, b in ex.map(one, cyc):
        if not b:
            print('miss', c); continue
        with lock:
            ap = grid.read(b['apcp']); asn = grid.read(b['asnow']) * 39.3701 if 'asnow' in b else np.full(len(st), np.nan)
            t = grid.read(b['tmp']) - 273.15; w = grid.read(b['wind'])
        out[c.isoformat()] = {'apcp_mm': [None if np.isnan(x) else round(float(x), 2) for x in ap],
                              'asnow_in': [None if np.isnan(x) else round(float(x), 2) for x in asn],
                              't_c': [None if np.isnan(x) else round(float(x), 1) for x in t],
                              'w_ms': [None if np.isnan(x) else round(float(x), 1) for x in w]}
        print('ok', c, flush=True)
json.dump({'ids': [p['id'] for p in st], 'dist_km': [round(float(x), 2) for x in grid.dist], 'cycles': out}, open('/tmp/fs/nbm_station_6h.json', 'w'))
print('done', len(out))
