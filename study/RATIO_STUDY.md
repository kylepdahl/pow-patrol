# Utah snow-to-liquid ratio study

Made by tools/ratio_study.py. 4537 snow days at 33 NOAA COOP stations (boards cleared daily), water years 2016-2026; curve fitted on 2016-2023 (3530 days), scored on 2024-2026 (1007 days).

## Curves (temperature F, ratio)

- current: [[0, 13], [10, 16], [18, 18], [24, 15], [28, 12], [32, 8], [35, 0]]
- new: [[0, 13], [6.0, 14.2], [10.0, 14.3], [14.0, 14.2], [18.0, 13.3], [22.0, 12.3], [26.0, 11.5], [30.0, 10.3], [32, 8], [35, 0]]
- new, fitted without Alta and Brighton: [[0, 13], [10.0, 14.9], [14.0, 14.6], [18.0, 13.7], [22.0, 13.3], [26.0, 12.3], [30.0, 11.0], [32, 8], [35, 0]]
- big-day factor on the day's snow (inches, factor), fitted on 2016-2023 colder days: [[7.3, 1.0], [10.4, 0.89], [13.6, 0.83], [17.6, 0.77], [23.5, 0.76]]

## Measured ratio by daily mean temperature (total snow / total water)

| F | train | test | Alta + Brighton, all years |
|---|---|---|---|
| 6 | 13.5 (31 days) | - | - |
| 10 | 15.0 (105 days) | - | 14.8 (72 days) |
| 14 | 14.5 (210 days) | 14.1 (38 days) | 14.7 (110 days) |
| 18 | 13.0 (355 days) | 13.1 (78 days) | 12.3 (158 days) |
| 22 | 12.3 (523 days) | 11.3 (166 days) | 10.8 (234 days) |
| 26 | 11.7 (691 days) | 10.8 (190 days) | 10.0 (224 days) |
| 30 | 10.4 (689 days) | 10.4 (163 days) | 8.8 (151 days) |
| 34 | 8.9 (565 days) | 8.2 (197 days) | 7.2 (118 days) |
| 38 | 7.5 (216 days) | 7.3 (88 days) | - |

## Held-out winters 2024-2026: snow depth from measured water x ratio, vs measured new snow

| days | curve | mean error | typical miss | total | days |
|---|---|---|---|---|---|
| all days | current | +0.11 in | 2.02 in | +3% | 1007 |
| all days | new | -0.56 in | 1.74 in | -14% | 1007 |
| all days | new + big-day | -0.79 in | 1.68 in | -19% | 1007 |
| days averaging 30 F or colder | current | +1.38 in | 2.07 in | +27% | 592 |
| days averaging 30 F or colder | new | +0.23 in | 1.58 in | +5% | 592 |
| days averaging 30 F or colder | new + big-day | -0.15 in | 1.49 in | -3% | 592 |
| colder days, Alta and Brighton only | current | +2.45 in | 2.87 in | +38% | 238 |
| colder days, Alta and Brighton only | new | +0.82 in | 1.95 in | +13% | 238 |
| colder days, Alta and Brighton only | new + big-day | +0.03 in | 1.74 in | +0% | 238 |
| colder days, other stations | current | +0.67 in | 1.53 in | +16% | 354 |
| colder days, other stations | new | -0.16 in | 1.33 in | -4% | 354 |
| colder days, other stations | new + big-day | -0.27 in | 1.33 in | -7% | 354 |
| colder days, 1" of water or more | current | +8.08 in | 8.49 in | +62% | 50 |
| colder days, 1" of water or more | new | +4.17 in | 5.15 in | +32% | 50 |
| colder days, 1" of water or more | new + big-day | +0.60 in | 3.97 in | +5% | 50 |

## Why not SNOTEL

SNOTEL depth gain over water gain on 27073 snow days has a median ratio of 7.1 (6.7 on bare ground), against about 11 on the cleared boards. Its depth sensor is never cleared, so a day's gain is new snow minus the settling of the whole pack. The current curve comes out +77% against it, which says more about settling than about the curve. Forecast scoring against SNOTEL should use water, or call depth gain settled snow.

## Crest-level air (NOAA RAP 700 hPa, 2021 on)

On 1404 colder days, what the new curve leaves unexplained barely follows 700 hPa temperature (correlation -0.12), 700 hPa wind (0.01) or station elevation (-0.07). Station temperature alone correlates -0.19 with the ratio, 700 hPa temperature -0.22. Not worth a new forecast input yet.
