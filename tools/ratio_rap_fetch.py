#!/usr/bin/env python3
"""Fetch crest-level (700 hPa) temperature, humidity and wind from NOAA's Rapid Refresh (RAP) analyses at each Utah
COOP snow-board station (tools/ratio_coop_fetch.py), for the days the ratio study counts as snow days. Lets the study test whether crest-level air
predicts snow-to-liquid ratio better than the station's own air temperature (Alcott & Steenburgh 2010 found it
does at Alta).

Source: NOAA RAP 13 km analyses on the NOAA Open Data Dissemination bucket s3://noaa-rap-pds (NOAA data, public
domain, no restrictions on commercial use). The bucket starts on 2021-02-22, so this covers winters 2021-2026.
Reads only the four 700 hPa fields from each file with HTTP range requests.
Output: study/rap700_coop_ut.csv.gz with station, date, t700_f, rh700, wind700_mph: the mean of 18 UTC the day
before and 00, 06, 12 UTC on the date, i.e. 11 am to 5 am Mountain Standard Time, roughly the 24 hours the
observer's morning board covers."""
import csv, gzip, json, os, sys, tempfile
from concurrent.futures import ThreadPoolExecutor
from datetime import date, timedelta

import eccodes
import numpy as np
import requests

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(HERE, 'tools'))
import ratio_study as R

BASE = 'https://noaa-rap-pds.s3.amazonaws.com'
WANT = ('TMP:700 mb:anl', 'RH:700 mb:anl', 'UGRD:700 mb:anl')
S = requests.Session()
eccodes.codes_grib_multi_support_on()


def ranges(idx_text):
    lines = [l.split(':') for l in idx_text.strip().split('\n')]
    offs = sorted({int(l[1]) for l in lines})
    out = {}
    for l in lines:
        key = ':'.join(l[3:6])
        if key in WANT:
            o = int(l[1]); nxt = [x for x in offs if x > o]
            out[key] = (o, nxt[0] - 1 if nxt else '')
    return out


def cycle(d, hh):
    url = f'{BASE}/rap.{d:%Y%m%d}/rap.t{hh:02d}z.awp130pgrbf00.grib2'
    try:
        r = S.get(url + '.idx', timeout=30)
        if r.status_code != 200:
            return None
        rg = ranges(r.text)
        if len(rg) < 3:
            return None
        blob = b''.join(S.get(url, headers={'Range': f'bytes={a}-{b}'}, timeout=60).content for a, b in rg.values())
    except requests.RequestException:
        return None
    fields = {}
    with tempfile.TemporaryFile() as f:
        f.write(blob); f.seek(0)
        while True:
            gid = eccodes.codes_grib_new_from_file(f)
            if gid is None:
                break
            name = eccodes.codes_get(gid, 'shortName')
            fields[name] = eccodes.codes_get_values(gid)
            if 'll' not in G:
                G['ll'] = (eccodes.codes_get_array(gid, 'latitudes'), eccodes.codes_get_array(gid, 'longitudes'))
            eccodes.codes_release(gid)
    return fields if {'t', 'r', 'u', 'v'} <= set(fields) else None


G = {}


def main():
    days = R.load_coop()
    dates = sorted({x['d'] for x in days if x['d'] >= date(2021, 2, 23)})
    st = {x['sid']: (x['la'], x['lo']) for x in days}
    jobs = [(d, d - timedelta(days=1), 18) for d in dates] + [(d, d, h) for d in dates for h in (0, 6, 12)]
    with ThreadPoolExecutor(16) as ex:
        got = list(ex.map(lambda j: (j[0], cycle(j[1], j[2])), jobs))
    lat, lon = G['ll']; lon = np.where(lon > 180, lon - 360, lon)
    near = {s: int(np.argmin((lat - la) ** 2 + ((lon - lo) * np.cos(np.radians(la))) ** 2)) for s, (la, lo) in st.items()}
    acc = {}
    for d, f in got:
        if f:
            acc.setdefault(d, []).append(f)
    n = 0
    with gzip.open(os.path.join(HERE, 'study', 'rap700_coop_ut.csv.gz'), 'wt', newline='') as out:
        w = csv.writer(out); w.writerow(['station', 'date', 't700_f', 'rh700', 'wind700_mph', 'cycles'])
        for x in days:
            fs = acc.get(x['d'])
            if not fs:
                continue
            i = near[x['sid']]
            t = np.mean([(f['t'][i] - 273.15) * 1.8 + 32 for f in fs]); rh = np.mean([f['r'][i] for f in fs])
            wd = np.mean([np.hypot(f['u'][i], f['v'][i]) * 2.237 for f in fs])
            w.writerow([x['sid'], x['d'].isoformat(), round(t, 1), round(rh), round(wd, 1), len(fs)]); n += 1
    print('dates', len(dates), 'with data', len(acc), 'rows', n, 'missing cycles', sum(1 for _, f in got if not f))


if __name__ == '__main__':
    main()
