"""Season snow history for every SNOTEL station, for the "Measured snow nearby" card on resort pages.

Data: USDA NRCS SNOTEL via the AWDB REST API (public domain U.S. government data, same source as
build_forecast.snotel_measured). Fetched at build time so browsers never call NRCS.
Writes snotel.json (not committed):
  {updated, start, s:{place_id:{dt, d:[depth in, per day from start], w:[snow water equivalent in],
                               wm: median SWE for the last day or null, dm: median depth or null}}}
Daily values are the station's midnight readings; a missing day is null. A failure writes no stations,
and resort pages then simply leave the card out.
"""
import json
import os
import sys
import time
from datetime import date, datetime, timedelta, timezone

import requests

HERE = os.path.dirname(os.path.abspath(__file__))
URL = 'https://wcc.sc.egov.usda.gov/awdbRestApi/services/v1/data'
BATCH = 40


def season_start(today):
    """October 1 of the current snow (water) year."""
    return date(today.year if today.month >= 10 else today.year - 1, 10, 1)


def parse(rec, start, end):
    n = (end - start).days + 1
    out = {'d': [None] * n, 'w': [None] * n, 'wm': None, 'dm': None, 'dt': None}
    last = None
    for blk in rec.get('data', []):
        code = (blk.get('stationElement') or {}).get('elementCode')
        key = {'SNWD': 'd', 'WTEQ': 'w'}.get(code)
        if not key:
            continue
        for v in blk.get('values', []):
            try:
                k = (date.fromisoformat(v['date'][:10]) - start).days
            except (KeyError, ValueError):
                continue
            if 0 <= k < n and v.get('value') is not None:
                out[key][k] = round(float(v['value']), 1)
                last = k if last is None else max(last, k)
            if 0 <= k < n and v.get('median') is not None:
                out[key + 'm'] = (k, round(float(v['median']), 1))
    if last is None:
        return None
    # medians only for the newest day that has a value, so "% of median" compares like with like
    for key in ('w', 'd'):
        m = out[key + 'm']
        out[key + 'm'] = m[1] if m and m[0] == last and out[key][last] is not None else None
    for key in ('d', 'w'):
        out[key] = out[key][:last + 1]
    out['dt'] = (start + timedelta(days=last)).isoformat()
    return out


def main():
    places = json.load(open(os.path.join(HERE, 'places.json')))['places']
    st = [p for p in places if p['k'] == 's' and p.get('tri')]
    today = datetime.now(timezone.utc).date()
    start = season_start(today)
    res, fails = {}, 0
    s = requests.Session()
    s.headers['User-Agent'] = 'PowPatrol/1.0 (snow forecast site)'
    for i in range(0, len(st), BATCH):
        chunk = st[i:i + BATCH]
        params = {'stationTriplets': ','.join(p['tri'] for p in chunk), 'elements': 'SNWD,WTEQ', 'duration': 'DAILY',
                  'beginDate': start.isoformat(), 'endDate': today.isoformat(), 'centralTendencyType': 'MEDIAN'}
        data = None
        for t in range(3):
            try:
                r = s.get(URL, params=params, timeout=40)
                if r.status_code == 200:
                    data = r.json()
                    break
            except (requests.RequestException, ValueError):
                pass
            time.sleep(2 * (t + 1))
        if not data:
            fails += 1
            print('  SNOTEL history batch failed', i, file=sys.stderr)
            if fails >= 2 and not res:
                break
            continue
        by = {p['tri']: p['id'] for p in chunk}
        for rec in data:
            pid = by.get(rec.get('stationTriplet'))
            v = parse(rec, start, today) if pid else None
            if v:
                res[pid] = v
    json.dump({'updated': datetime.now(timezone.utc).strftime('%Y-%m-%dT%H:%MZ'), 'start': start.isoformat(), 's': res},
              open(os.path.join(HERE, 'snotel.json'), 'w'), separators=(',', ':'))
    print('SNOTEL history:', len(res), 'of', len(st), 'stations')


if __name__ == '__main__':
    try:
        main()
    except Exception as e:   # extra card only: never block the forecast or the deploy
        print(f'SNOTEL history skipped: {e!r}', file=sys.stderr)
        json.dump({'s': {}}, open(os.path.join(HERE, 'snotel.json'), 'w'))
