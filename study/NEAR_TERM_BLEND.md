# First days of the forecast: which models, how much each (Dec 2026)

Question: would more GFS, or adding NOAA's 3 km HRRR, make the first two days closer to what actually falls on the
mountain? And are we reading each model at the ski area's own spot and height?

## How it was scored

- Truth: NOAA GHCN-Daily COOP snow boards (public domain), 37 boards near ski areas in the lower 48, cleared once a day.
  Each day is compared over the board's own 24 h window (its observation time), not midnight to midnight.
  CoCoRaHS boards were left out (their reuse terms are unclear).
- Forecasts: archived 00z runs, December to March of 2024-25 and 2025-26 (242 runs). NBM, GFS and HRRR from NOAA's
  AWS Open Data buckets (public domain); ECMWF IFS open data from its AWS mirror (CC BY 4.0).
- Day 1 is the 24 h window starting 6 to 30 h after the run; day 2 starts a day later. HRRR runs reach 48 h, so it
  only covers day 1 in this test.
- Every model's snow is worked out at the board's height: temperature shifted 6.5 C/km from the model's own terrain
  height, then our measured snow-to-liquid curve (RATIO_STUDY.md). NBM keeps its own snowfall field, shifted the same way.
- Scores: mean absolute error per day (MAE, inches), correlation (r), total forecast / total measured (ratio),
  and how much of the snow on measured days of 6 in or more the forecast caught ("big").

## Day 1

| Blend | 2024-25 MAE | r | ratio | big | 2025-26 MAE | r | ratio | big |
|---|---|---|---|---|---|---|---|---|
| Live today: NBM 3 : ECMWF 1, ECMWF not shifted | 0.817 | 0.637 | 1.00 | 0.65 | 0.600 | 0.732 | 1.02 | 0.76 |
| NBM alone | 0.853 | 0.618 | 1.01 | 0.68 | 0.634 | 0.714 | 1.03 | 0.80 |
| **New: NBM 0.4, GFS 0.2, HRRR 0.2, ECMWF 0.2** | **0.798** | **0.650** | 1.03 | 0.65 | **0.579** | **0.741** | 1.04 | 0.76 |

Single models on day 1 (2025-26): NBM MAE 0.63 r 0.71; HRRR 0.68 / 0.69; GFS 0.66 / 0.67; ECMWF 0.59 / 0.68.
Shifting GFS and ECMWF to the board's height clearly helps them (GFS 0.66 vs 0.76 unshifted, ECMWF 0.59 vs 0.65), so
the new blend shifts all four. Blends that lean hardest on ECMWF score a little better on MAE but catch less of the
big days (about 0.6 to 0.7), which moves us further from what skiers see on powder days, so they were not used.

## Day 2 (no HRRR yet)

| Blend | 2024-25 MAE | r | big | 2025-26 MAE | r | big |
|---|---|---|---|---|---|---|
| Live today | 0.850 | 0.611 | 0.46 | 0.626 | 0.668 | 0.53 |
| **New: NBM 0.5, GFS 0.25, ECMWF 0.25** | **0.836** | 0.610 | 0.44 | **0.606** | **0.687** | 0.53 |

In the build, HRRR's share goes to the other three once HRRR stops at 48 h, which gives exactly this day 2 mix.

## What this does not fix

On big measured days every model, alone or blended, catches only about two thirds to four fifths of the snow a day
ahead. Blending cannot close that; it is a limit of today's models at single points.

## Past days at the resort's own spot

Same boards, NBM's 0-6 h snow at the ski area's grid cell shifted to its height (what the site does now): 0.94 of
measured in 2025-26 and 0.98 in 2024-25 (r 0.75 / 0.69). The average of the 3x3 cells around it was a hair better
(0.95 / 1.00, r 0.76 / 0.70); taking the snowiest nearby cell ran 40 to 50% high overall. So NBM at the resort point is
not low against measured mountain boards; the big gap is with resort reports, which we cannot use as data.

Scripts: tools/near_term_fetch.py, tools/near_term_score.py, tools/near_term_blend.py.
