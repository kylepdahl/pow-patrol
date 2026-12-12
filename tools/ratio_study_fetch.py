#!/usr/bin/env python3
"""Fetch measured daily snow data for Utah SNOTEL stations, for checking our snow-to-liquid ratio (SLR) curve.

Data: USDA NRCS SNOTEL via the AWDB REST API (public domain U.S. government data; the same source the site
already uses). Run by .github/workflows/ratio-study.yml on the ratio-utah branch, because the NRCS server
is reachable from GitHub's runners. Writes study/snotel_ut_daily.csv.gz with one row per station and day:
  triplet, elevation_ft, date, snwd_in (depth), wteq_in (snow water equivalent), prec_in (season precip),
  tavg_f, tmin_f, tmax_f (air temperature)
Water years 2016-2026 (Oct 1 2015 onward). Nothing here is used by the live forecast."""
import csv, gzip, json, os, sys, time
from datetime import date

import requests

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
URL = 'https://wcc.sc.egov.usda.gov/awdbRestApi/services/v1/data'
ELEM = ['SNWD', 'WTEQ', 'PREC', 'TAVG', 'TMIN', 'TMAX']


def main():
    places = json.load(open(os.path.join(HERE, 'places.json')))['places']
    st = [p for p in places if p['k'] == 's' and p.get('st') == 'UT' and p.get('tri')]
    s = requests.Session()
    s.headers['User-Agent'] = 'PowPatrol/1.0 (snow forecast site; ratio study)'
    rows = {}
    for p in st:
        for y0 in range(2015, 2026):   # one water year per call keeps answers small
            params = {'stationTriplets': p['tri'], 'elements': ','.join(ELEM), 'duration': 'DAILY',
                      'beginDate': f'{y0}-10-01', 'endDate': f'{y0 + 1}-06-30'}
            data = None
            for t in range(3):
                try:
                    r = s.get(URL, params=params, timeout=60)
                    if r.status_code == 200:
                        data = r.json()
                        break
                except (requests.RequestException, ValueError):
                    pass
                time.sleep(2 * (t + 1))
            if not data:
                print('failed', p['tri'], y0, file=sys.stderr)
                continue
            for rec in data:
                for blk in rec.get('data', []):
                    code = (blk.get('stationElement') or {}).get('elementCode')
                    if code not in ELEM:
                        continue
                    for v in blk.get('values', []):
                        if v.get('value') is None:
                            continue
                        rows.setdefault((p['tri'], v['date'][:10]), {})[code] = v['value']
        print(p['tri'], len(rows), flush=True)
    os.makedirs(os.path.join(HERE, 'study'), exist_ok=True)
    elev = {p['tri']: p['e'] for p in st}
    with gzip.open(os.path.join(HERE, 'study', 'snotel_ut_daily.csv.gz'), 'wt', newline='') as f:
        w = csv.writer(f)
        w.writerow(['triplet', 'elevation_ft', 'date', 'snwd_in', 'wteq_in', 'prec_in', 'tavg_f', 'tmin_f', 'tmax_f'])
        for (tri, d), v in sorted(rows.items()):
            w.writerow([tri, elev[tri], d] + [v.get(k, '') for k in ELEM])
    print('rows', len(rows), 'stations', len(st))


if __name__ == '__main__':
    main()
