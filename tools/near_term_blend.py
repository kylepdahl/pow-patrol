# Near-term blend study (Dec 2026), see study/NEAR_TERM_BLEND.md. Run: python3 tools/near_term_blend.py nbm,gfs,hrrr,ecm,hrrrA,gfs0,ecm0 nbm,gfs,hrrr,ecm 0 .4,.2,.2,.2
# Scratch files live under /tmp/rf and /tmp/ghcn (COOP station list and GHCN-Daily truth, NOAA, public domain).
import json, sys, numpy as np, itertools
R = json.load(open('/tmp/rf/fc_pairs.json'))
MODELS = sys.argv[1].split(','); use = sys.argv[2].split(','); lead = int(sys.argv[3])
extra = [tuple(map(float, a.split(','))) for a in sys.argv[4:]]   # fixed weight sets to show
grid = [w for w in itertools.product(*[np.arange(0, 1.01, .1)] * len(use)) if abs(sum(w) - 1) < 1e-6]
cols = [MODELS.index(m) for m in use]
tot = {}
for k in (f'w2425|{lead}', f'w2526|{lead}'):
    v = R[k]; O = np.array([r[0] for r in v]); M = np.array([[np.nan if z is None else z for z in r[1]] for r in v])
    ok = ~np.isnan(M[:, cols]).any(axis=1); O2, M2 = O[ok], M[ok][:, cols]; big = O2 >= 6
    print('==', k, 'n', ok.sum())
    def st(w):
        x = M2 @ np.array(w)
        return np.mean(abs(x - O2)), np.corrcoef(x, O2)[0, 1], x.sum() / O2.sum(), x[big].sum() / O2[big].sum()
    for w in grid:
        tot.setdefault(w, []).append(st(w))
    for w in extra:
        a = st(w); print('  fixed', w, ' MAE %.3f r %.3f ratio %.2f big %.2f' % a)
print('== best combined (mean MAE both winters)')
for w, v in sorted(tot.items(), key=lambda kv: np.mean([x[0] for x in kv[1]]))[:8]:
    print(' ', ' '.join(f'{m}={x:.1f}' for m, x in zip(use, w)), ' | '.join('MAE %.3f r %.3f ratio %.2f big %.2f' % x for x in v))
