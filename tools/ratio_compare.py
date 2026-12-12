#!/usr/bin/env python3
"""Compare two forecast.json files (before and after a model change) and write a markdown table (default study/ratio_compare.md): the snow
totals for the next 1, 3, 5 and 10 days at Utah ski areas and the biggest changes anywhere. Used only on the
study branches by .github/workflows/ratio-compare.yml."""
import json, os, sys
from datetime import datetime

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def main(old_path, new_path, out_path='study/ratio_compare.md', label='with the new ratio curve'):
    old, new = json.load(open(old_path)), json.load(open(new_path))
    places = {p['id']: p for p in json.load(open(os.path.join(HERE, 'places.json')))['places']}
    if old['nbm_cycle'] != new['nbm_cycle']:
        print('model runs differ, not comparable:', old['nbm_cycle'], new['nbm_cycle']); sys.exit(1)
    today = datetime.utcnow().strftime('%Y-%m-%d')
    i0 = max(i for i, d in enumerate(new['dates']) if d <= today) if today >= new['dates'][0] else 0
    tot = lambda f, pid, n: sum(v or 0 for v in f['p'][pid][i0:i0 + n]) / 10   # forecast.json stores tenths of an inch
    L = [f"# Forecast before and after: {label}", '', f"NBM run {new['nbm_cycle']}, days starting {new['dates'][i0]}. Inches of snow.", '',
         '## Utah ski areas', '', '| place | 1 day | 3 days | 5 days | 10 days |', '|---|---|---|---|---|']
    ut = sorted([k for k in new['p'] if k in places and places[k].get('st') == 'UT' and places[k]['k'] == 'r' and k in old['p']],
                key=lambda k: -tot(new, k, 10))
    for k in ut:
        L.append(f"| {places[k]['n']} | " + ' | '.join(f"{tot(old, k, n):.1f} → {tot(new, k, n):.1f}" for n in (1, 3, 5, 10)) + ' |')
    ch = []
    for k in new['p']:
        if k in old['p'] and k in places:
            a, b = tot(old, k, 5), tot(new, k, 5)
            if a >= 3:
                ch.append((100 * (b / a - 1), a, b, k))
    ch.sort()
    tot_a = sum(x[1] for x in ch); tot_b = sum(x[2] for x in ch)
    L += ['', f"## All {len(ch)} places with 3 inches or more in the next 5 days", '', f"Total snow {tot_a:.0f} → {tot_b:.0f} inches ({100 * (tot_b / tot_a - 1):+.0f}%) .",
          '', '| place | state | 5 days before | after | change |', '|---|---|---|---|---|']
    for p, a, b, k in ch[:8] + ch[-5:]:
        L.append(f"| {places[k]['n']} | {places[k].get('st', '')} | {a:.1f} | {b:.1f} | {p:+.0f}% |")
    os.makedirs(os.path.join(HERE, 'study'), exist_ok=True)
    open(os.path.join(HERE, out_path), 'w').write('\n'.join(L) + '\n')
    print('\n'.join(L))


if __name__ == '__main__':
    main(*sys.argv[1:5])
