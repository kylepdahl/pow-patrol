"""Save one copy of the forecast per day in log/, so accuracy can later be scored against measured snow.

Runs after build_forecast.py. The first build of each America/Denver day writes log/YYYY-MM-DD.json.gz and
later builds that day leave it alone, so each file is the forecast as it stood at the start of that day.
Format: {updated, nbm_cycle, gfs_cycle, dates[7], p:{id:[tenths of inches per day]}, ranges:{qmd_cycle, windows, p}}.
dates[0] is the day the file is named for (the same day boundaries as forecast.json). Nothing here is shown on
the site; it is our own record, built only from our own forecast output.
"""
import gzip
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
DAYS = 7


def main():
    fc = json.load(open(os.path.join(HERE, 'forecast.json')))
    today = fc['dates'][15]                      # forecast.json: 15 past days, then today and 15 ahead
    logdir = os.path.join(HERE, 'log')
    path = os.path.join(logdir, today + '.json.gz')
    if os.path.exists(path):
        print(f'log: {today} already saved')
        return
    rec = {'updated': fc['updated'], 'nbm_cycle': fc.get('nbm_cycle'), 'gfs_cycle': fc.get('gfs_cycle'),
           'dates': fc['dates'][15:15 + DAYS],
           'p': {pid: v[15:15 + DAYS] for pid, v in fc['p'].items() if v and any(x is not None for x in v[15:15 + DAYS])}}
    try:
        rg = json.load(open(os.path.join(HERE, 'ranges.json')))
        rec['ranges'] = {k: rg.get(k) for k in ('qmd_cycle', 'windows', 'p')}
    except (OSError, ValueError):
        pass
    os.makedirs(logdir, exist_ok=True)
    with gzip.open(path, 'wt', compresslevel=9) as f:
        json.dump(rec, f, separators=(',', ':'))
    print(f'log: saved {today} ({len(rec["p"])} places, {os.path.getsize(path) // 1024} KB)')


if __name__ == '__main__':
    try:
        main()
    except Exception as e:   # the log is a side record: never block the forecast or the deploy
        print(f'log skipped: {e!r}', file=sys.stderr)
