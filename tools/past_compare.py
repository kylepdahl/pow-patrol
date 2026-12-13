"""Before/after check for the measured-water correction on past days.

Reads two forecast.json builds (correction off and on) and the per-station factors, and writes
study/past_correction.md with our own numbers only: per Utah ski area the last 48 hours and the last 15 days,
plus how much the correction moved totals by state. No outside forecast or resort numbers are read here."""
import json
import sys
from collections import defaultdict

before, after, factors, out = sys.argv[1:5]
b, a = json.load(open(before)), json.load(open(after))
fac = json.load(open(factors))
places = {p['id']: p for p in json.load(open('places.json'))['places']}
dates = a['dates']
t = dates.index(a['dates'][15])          # today sits at index 15
last2 = [t - 2, t - 1]                    # the two full days before today
past = list(range(0, t))


def tot(f, pid, idx):
    v = f['p'].get(pid)
    return None if v is None else sum((v[i] or 0) for i in idx) / 10


L = ['# Measured-water correction for past days', '',
     f"Builds compared: correction off vs on, NBM cycle {a['nbm_cycle']}, run {a['updated']}.", '',
     f"Past days scale the model's snow by measured SNOTEL water / model water at the nearest station "
     f"(3-day window, at most 2.5 times up; down to 0.85, or 0.6 when the station measured almost nothing). Last 48 hours = {dates[last2[0]]} and {dates[last2[1]]}.", '',
     '## Utah ski areas', '', '| Area | 48 h before | 48 h after | 15 days before | 15 days after |', '|---|---|---|---|---|']
ut = sorted((p for p in places.values() if p['k'] == 'r' and p.get('st') == 'UT'), key=lambda p: p['n'])
for p in ut:
    r = [tot(b, p['id'], last2), tot(a, p['id'], last2), tot(b, p['id'], past), tot(a, p['id'], past)]
    if None in r:
        continue
    L.append(f"| {p['n']} | {r[0]:.1f}\" | {r[1]:.1f}\" | {r[2]:.1f}\" | {r[3]:.1f}\" |")

L += ['', 'Factors used at each Utah ski area, last 4 days:', '', '| Area | ' + ' | '.join(dates[t - 4:t]) + ' |', '|---' * 5 + '|']
for p in ut:
    f = fac.get(p['id'], {})
    L.append(f"| {p['n']} | " + ' | '.join(f"{f[d]:.2f}" if d in f else '-' for d in dates[t - 4:t]) + ' |')
L += ['', '## How much totals moved, ski areas by state (15 days)', '', '| State | Areas | Before | After | Change |', '|---|---|---|---|---|']
agg = defaultdict(lambda: [0, 0.0, 0.0])
for pid, p in places.items():
    if p['k'] != 'r':
        continue
    x, y = tot(b, pid, past), tot(a, pid, past)
    if x is None or y is None:
        continue
    g = agg[p.get('st') or '?']
    g[0] += 1; g[1] += x; g[2] += y
for st, (k, x, y) in sorted(agg.items(), key=lambda kv: -kv[1][1]):
    if x > 0:
        L.append(f"| {st} | {k} | {x:.0f}\" | {y:.0f}\" | {100 * (y / x - 1):+.0f}% |")

L += ['', '## Station factors', '']
allf = sorted(c for f in fac.values() for c in f.values())
if allf:
    q = lambda r: allf[min(len(allf) - 1, int(r * len(allf)))]
    L.append(f"{len(fac)} places got factors; station-days {len(allf)}; median {q(.5):.2f}, "
             f"10th {q(.1):.2f}, 90th {q(.9):.2f}.")
L += ['', 'Utah SNOTEL stations, last 4 days:', '', '| Station | ' + ' | '.join(dates[t - 4:t]) + ' |', '|---' * 5 + '|']
for pid, f in sorted(fac.items()):
    p = places.get(pid)
    if p and p['k'] == 's' and p.get('st') == 'UT':
        L.append(f"| {p['n']} | " + ' | '.join(f"{f[d]:.2f}" if d in f else '-' for d in dates[t - 4:t]) + ' |')
open(out, 'w').write('\n'.join(L) + '\n')
print('\n'.join(L))
