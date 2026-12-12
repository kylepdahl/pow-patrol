#!/usr/bin/env python3
"""Fetch daily new-snow boards from NOAA cooperative (COOP) weather stations in Utah's mountains for the ratio study.

Why: SNOTEL measures total snow depth, which never gets cleared, so a day's depth gain is the new snow minus the
settling of everything under it. COOP observers measure new snowfall on a board they clear every day and melt the
same day's snow for its water, which is what a snow-to-liquid ratio is.

Source: NOAA NCEI Global Historical Climatology Network - Daily (GHCN-Daily) on the NOAA Open Data Dissemination
bucket s3://noaa-ghcn-pds. US COOP station data are US Government work, public domain, fine for commercial use.
Only stations whose ID starts with USC (NOAA's own cooperative network) are used, at 1,800 m (5,900 ft) or higher,
with snowfall records from before 2012 through 2020 or later.
Output: study/ghcn_coop_ut.csv.gz with station, name, lat, lon, elevation_ft, date, snow_in, prcp_in, tmax_f,
tmin_f, obs_time (local hour the observer cleared the board), Nov-Apr from water year 2016 on."""
import csv, gzip, io, os
from concurrent.futures import ThreadPoolExecutor

import requests

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
BASE = 'https://noaa-ghcn-pds.s3.amazonaws.com'


def main():
    stations = {l[:11]: (float(l[12:20]), float(l[21:30]), float(l[31:37]), l[38:40], l[41:71].strip())
                for l in requests.get(BASE + '/ghcnd-stations.txt', timeout=120).text.splitlines()}
    inv = requests.get(BASE + '/ghcnd-inventory.txt', timeout=300).text.splitlines()
    ids = sorted({l[:11] for l in inv if l.startswith('USC') and l[31:35] == 'SNOW' and int(l[36:40]) <= 2012
                  and int(l[41:45]) >= 2020 and stations[l[:11]][3] == 'UT' and stations[l[:11]][2] >= 1800})

    def one(sid):
        days = {}
        for r in csv.DictReader(io.StringIO(requests.get(f'{BASE}/csv/by_station/{sid}.csv', timeout=120).text)):
            if r['DATE'] < '20151001' or r['DATE'][4:6] not in ('11', '12', '01', '02', '03', '04') or r['Q_FLAG']:
                continue
            if r['ELEMENT'] in ('SNOW', 'PRCP', 'TMAX', 'TMIN'):
                days.setdefault(r['DATE'], {})[r['ELEMENT']] = (r['DATA_VALUE'], r['M_FLAG'], r['OBS_TIME'])
        return sid, days

    with ThreadPoolExecutor(8) as ex:
        got = list(ex.map(one, ids))
    os.makedirs(os.path.join(HERE, 'study'), exist_ok=True)
    n = 0
    with gzip.open(os.path.join(HERE, 'study', 'ghcn_coop_ut.csv.gz'), 'wt', newline='') as f:
        w = csv.writer(f)
        w.writerow(['station', 'name', 'lat', 'lon', 'elevation_ft', 'date', 'snow_in', 'prcp_in', 'tmax_f', 'tmin_f', 'obs_time'])
        for sid, days in got:
            la, lo, el, _, name = stations[sid]
            for d, v in sorted(days.items()):
                if not {'SNOW', 'PRCP', 'TMAX', 'TMIN'} <= set(v) or v['PRCP'][1] in ('T', 'P'):
                    continue
                w.writerow([sid, name, la, lo, round(el * 3.2808), f'{d[:4]}-{d[4:6]}-{d[6:]}', round(float(v['SNOW'][0]) / 25.4, 2),
                            round(float(v['PRCP'][0]) / 254, 3), round(float(v['TMAX'][0]) / 10 * 1.8 + 32, 1),
                            round(float(v['TMIN'][0]) / 10 * 1.8 + 32, 1), v['PRCP'][2]])
                n += 1
    print('stations', len(ids), 'rows', n)


if __name__ == '__main__':
    main()
