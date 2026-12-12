#!/usr/bin/env python3
"""Check Pow Patrol's snow-to-liquid ratio (SLR) curve against measured Utah snow, and fit a better one.

Inputs (all public domain NOAA/NRCS data, fetched by the other tools/ratio_*_fetch.py scripts):
  study/ghcn_coop_ut.csv.gz     NOAA COOP stations: new snow on a board cleared daily + the same snow melted (main test)
  study/snotel_ut_daily.csv.gz  NRCS SNOTEL: total depth and water from snow pillows (shows why it can't set the ratio)
  study/rap700_coop_ut.csv.gz   NOAA RAP 700 hPa (crest-level) temperature and wind at the COOP stations, 2021 on
Each curve is judged by turning the day's measured water into snow depth and comparing with the measured depth, so
only the ratio is tested, not a precipitation forecast. Fitted on water years 2016-2023, tested on 2024-2026.
The temperature is the day's (max+min)/2 at the station. That is a fair stand-in for the air the snow fell through
on cold days only: on a day averaging 34 F the snow usually fell in the cold part of the day while the forecast uses
the temperature at the hour, so days averaging above 30 F are reported separately and the curve's warm end
(rain/snow changeover) is left alone.
Writes study/ratio_report.json and study/RATIO_STUDY.md."""
import csv, gzip, json, os
from datetime import date, timedelta

import numpy as np

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
STUDY = os.path.join(HERE, 'study')
CURRENT = [[0, 13], [10, 16], [18, 18], [24, 15], [28, 12], [32, 8], [35, 0]]
COLD = 30          # days averaging at or below this (F) are where a daily mean temperature stands for the snowfall
CANYONS = ('ALTA', 'SILVER LAKE BRIGHTON')


def wy(d):
    return d.year + (d.month >= 10)


def curve(pts):
    xs, ys = [p[0] for p in pts], [p[1] for p in pts]
    return lambda t: np.where(np.asarray(t) >= xs[-1], 0.0, np.interp(t, xs, ys, left=ys[0]))


def load_coop():
    out = []
    for r in csv.DictReader(gzip.open(os.path.join(STUDY, 'ghcn_coop_ut.csv.gz'), 'rt')):
        sn, pr = float(r['snow_in']), float(r['prcp_in'])
        if pr < 0.1 or sn <= 0 or not 2 <= sn / pr <= 40:    # 0.1" of water at least; ratios outside 2-40 are typos
            continue
        d = date.fromisoformat(r['date'])
        out.append({'sid': r['station'], 'name': r['name'], 'la': float(r['lat']), 'lo': float(r['lon']), 'el': float(r['elevation_ft']),
                    'd': d, 'wy': wy(d), 'swe': pr, 'dep': sn, 'slr': sn / pr, 't': (float(r['tmax_f']) + float(r['tmin_f'])) / 2})
    return out


def load_snotel():
    """Station days where the pillow and the precipitation gauge both gained at least 0.3" of water and depth rose."""
    rows = {}
    for r in csv.DictReader(gzip.open(os.path.join(STUDY, 'snotel_ut_daily.csv.gz'), 'rt')):
        g = lambda k: float(r[k]) if r[k] != '' else None
        rows.setdefault(r['triplet'], {})[date.fromisoformat(r['date'])] = (g('snwd_in'), g('wteq_in'), g('prec_in'), g('tavg_f'))
    out = []
    for tri, st in rows.items():
        for d, (sd, sw, pr, ta) in st.items():
            p = st.get(d - timedelta(days=1))
            if not p or None in (sd, sw, pr, ta, p[0], p[1], p[2]):
                continue
            dsw, dsd, dpr = sw - p[1], sd - p[0], pr - p[2]
            if dsw < 0.3 or dsd <= 0 or abs(dpr - dsw) > max(.2, .4 * dsw) or not 2 <= dsd / dsw <= 40:
                continue
            out.append({'d': d, 'wy': wy(d), 'swe': dsw, 'dep': dsd, 'slr': dsd / dsw, 't': ta, 'prior': p[0]})
    return out


def score(days, pts):
    a = lambda k: np.array([x[k] for x in days])
    t, sw, dp = a('t'), a('swe'), a('dep')
    p = sw * curve(pts)(t)
    return {'days': len(days), 'bias_in': round(float(np.mean(p - dp)), 2), 'mae_in': round(float(np.mean(abs(p - dp))), 2),
            'total_pct': round(float(100 * (p.sum() / dp.sum() - 1))), 'measured_in': round(float(dp.mean()), 2)}


def binned(days, step=4):
    """Measured ratio by temperature, weighted by water (total depth / total water), so big days count most."""
    a = lambda k: np.array([x[k] for x in days])
    t, sw, dp = a('t'), a('swe'), a('dep')
    out = []
    for lo in range(0, 40, step):
        m = (t >= lo) & (t < lo + step)
        if m.sum() >= 30:
            out.append([lo + step / 2, round(float(dp[m].sum() / sw[m].sum()), 1), int(m.sum())])
    return out


def fit(days):
    b = binned(days)
    ys = [x[1] for x in b]
    sm = [round(float(np.mean(ys[max(0, i - 1):i + 2])), 1) for i in range(len(ys))]
    cold = [[x[0], s] for x, s in zip(b, sm) if x[0] <= COLD]
    # below the coldest bin keep the current 0 F value; above 30 F keep the current changeover to rain
    return [[0, CURRENT[0][1]]] + cold + [p for p in CURRENT if p[0] > COLD]


def fit_compaction(days, pts):
    """A once-a-day board loses depth on heavy days as the new snow packs down under itself. Factor on the day's
    snow (as our curve predicts it from the day's water) = measured / predicted, binned by predicted inches on
    colder days, never above 1 and never rising with more snow."""
    c = [x for x in days if x['t'] <= COLD]
    S = np.array([x['swe'] for x in c]) * curve(pts)(np.array([x['t'] for x in c])); D = np.array([x['dep'] for x in c])
    out = []
    for lo, hi in ((6, 9), (9, 12), (12, 16), (16, 20), (20, 30)):
        m = (S >= lo) & (S < hi)
        if m.sum() >= 20:
            out.append([round(float(S[m].mean()), 1), min(1.0, round(float(D[m].sum() / S[m].sum()), 2))])
    for i in range(1, len(out)):
        out[i][1] = min(out[i][1], out[i - 1][1])
    return [[out[0][0], 1.0]] + out[1:] if out else []


def compaction(S, pts):
    """Factor from fit_compaction's table for predicted daily snow S (inches): 1 below the first point, flat past the last."""
    return np.interp(S, [p[0] for p in pts], [p[1] for p in pts]) if pts else np.ones_like(S)


def score_compacted(days, pts, comp):
    a = lambda k: np.array([x[k] for x in days])
    S = a('swe') * curve(pts)(a('t')); dp = a('dep')
    p = S * compaction(S, comp)
    return {'days': len(days), 'bias_in': round(float(np.mean(p - dp)), 2), 'mae_in': round(float(np.mean(abs(p - dp))), 2),
            'total_pct': round(float(100 * (p.sum() / dp.sum() - 1))), 'measured_in': round(float(dp.mean()), 2)}


def main():
    coop = load_coop()
    train = [x for x in coop if x['wy'] <= 2023]
    test = [x for x in coop if x['wy'] >= 2024]
    new = fit(train)
    groups = {'all days': lambda x: True, f'days averaging {COLD} F or colder': lambda x: x['t'] <= COLD,
              f'colder days, Alta and Brighton only': lambda x: x['t'] <= COLD and x['name'] in CANYONS,
              f'colder days, other stations': lambda x: x['t'] <= COLD and x['name'] not in CANYONS,
              f'colder days, 1" of water or more': lambda x: x['t'] <= COLD and x['swe'] >= 1}
    rep = {'coop_days': len(coop), 'coop_stations': len({x['sid'] for x in coop}), 'train_days': len(train), 'test_days': len(test),
           'current': CURRENT, 'new': new, 'binned_train': binned(train), 'binned_test': binned(test),
           'binned_canyons_all_years': binned([x for x in coop if x['name'] in CANYONS]),
           'fit_without_alta_brighton': fit([x for x in train if x['name'] not in CANYONS]), 'test_scores': {}}
    comp = fit_compaction(train, new)
    rep['compaction'] = comp
    for g, f in groups.items():
        s = [x for x in test if f(x)]
        rep['test_scores'][g] = {'current': score(s, CURRENT), 'new': score(s, new), 'new + big-day': score_compacted(s, new, comp)}
    # SNOTEL: depth gain against the same curves, by how much snow was already on the ground
    sno = load_snotel()
    rep['snotel'] = {'days': len(sno), 'median_ratio': round(float(np.median([x['slr'] for x in sno])), 1),
                     'median_ratio_bare_ground': round(float(np.median([x['slr'] for x in sno if x['prior'] < 3])), 1),
                     'current_total_pct': score(sno, CURRENT)['total_pct']}
    # crest level: does 700 hPa temperature or wind explain what the station temperature leaves over?
    rp = os.path.join(STUDY, 'rap700_coop_ut.csv.gz')
    if os.path.exists(rp):
        rap = {(r['station'], r['date']): (float(r['t700_f']), float(r['wind700_mph'])) for r in csv.DictReader(gzip.open(rp, 'rt'))}
        c = [dict(x, t7=rap[(x['sid'], str(x['d']))][0], w7=rap[(x['sid'], str(x['d']))][1]) for x in coop
             if (x['sid'], str(x['d'])) in rap and x['t'] <= COLD]
        a = lambda k: np.array([x[k] for x in c])
        res = np.log(a('slr') / curve(new)(a('t')))
        rep['crest_level'] = {'days': len(c), 'corr_resid_t700': round(float(np.corrcoef(a('t7'), res)[0, 1]), 2),
                              'corr_resid_wind700': round(float(np.corrcoef(a('w7'), res)[0, 1]), 2),
                              'corr_resid_elevation': round(float(np.corrcoef(a('el'), res)[0, 1]), 2),
                              'corr_logratio_station_t': round(float(np.corrcoef(a('t'), np.log(a('slr')))[0, 1]), 2),
                              'corr_logratio_t700': round(float(np.corrcoef(a('t7'), np.log(a('slr')))[0, 1]), 2)}
    json.dump(rep, open(os.path.join(STUDY, 'ratio_report.json'), 'w'), indent=1)
    L = ['# Utah snow-to-liquid ratio study', '', f"Made by tools/ratio_study.py. {rep['coop_days']} snow days at {rep['coop_stations']} NOAA COOP stations "
         f"(boards cleared daily), water years 2016-2026; curve fitted on 2016-2023 ({rep['train_days']} days), scored on 2024-2026 ({rep['test_days']} days).", '',
         '## Curves (temperature F, ratio)', '', f"- current: {CURRENT}", f"- new: {new}",
         f"- new, fitted without Alta and Brighton: {rep['fit_without_alta_brighton']}",
         f"- big-day factor on the day's snow (inches, factor), fitted on 2016-2023 colder days: {rep['compaction']}", '',
         '## Measured ratio by daily mean temperature (total snow / total water)', '', '| F | train | test | Alta + Brighton, all years |', '|---|---|---|---|']
    tb, sb, cb = ({x[0]: x for x in rep[k]} for k in ('binned_train', 'binned_test', 'binned_canyons_all_years'))
    for k in sorted(set(tb) | set(sb)):
        f = lambda d: f"{d[k][1]} ({d[k][2]} days)" if k in d else '-'
        L.append(f"| {k:g} | {f(tb)} | {f(sb)} | {f(cb)} |")
    L += ['', '## Held-out winters 2024-2026: snow depth from measured water x ratio, vs measured new snow', '',
          '| days | curve | mean error | typical miss | total | days |', '|---|---|---|---|---|---|']
    for g, v in rep['test_scores'].items():
        for k in ('current', 'new', 'new + big-day'):
            s = v[k]
            L.append(f"| {g} | {k} | {s['bias_in']:+.2f} in | {s['mae_in']:.2f} in | {s['total_pct']:+d}% | {s['days']} |")
    s = rep['snotel']
    L += ['', '## Why not SNOTEL', '', f"SNOTEL depth gain over water gain on {s['days']} snow days has a median ratio of {s['median_ratio']} "
          f"({s['median_ratio_bare_ground']} on bare ground), against about 11 on the cleared boards. Its depth sensor is never cleared, so a day's gain "
          f"is new snow minus the settling of the whole pack. The current curve comes out {s['current_total_pct']:+d}% against it, which says more about "
          'settling than about the curve. Forecast scoring against SNOTEL should use water, or call depth gain settled snow.']
    if 'crest_level' in rep:
        c = rep['crest_level']
        L += ['', '## Crest-level air (NOAA RAP 700 hPa, 2021 on)', '', f"On {c['days']} colder days, what the new curve leaves unexplained barely follows "
              f"700 hPa temperature (correlation {c['corr_resid_t700']}), 700 hPa wind ({c['corr_resid_wind700']}) or station elevation "
              f"({c['corr_resid_elevation']}). Station temperature alone correlates {c['corr_logratio_station_t']} with the ratio, 700 hPa temperature "
              f"{c['corr_logratio_t700']}. Not worth a new forecast input yet."]
    open(os.path.join(STUDY, 'RATIO_STUDY.md'), 'w').write('\n'.join(L) + '\n')
    print('\n'.join(L))


if __name__ == '__main__':
    main()
