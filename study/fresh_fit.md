# Fresh-snow calibration

Target: what a 24-hour snow board would show from the water the SNOTEL station measured (our COOP-board ratio curve at the NBM temperature shifted to the station elevation, then the site's big-day factor). Ours: our snow from the NBM 0-6 h window, as the site shows it. Snow days: water gained and the gauge agrees within 30%. Factor fitted on winter 2025-26 (Dec-Mar), tested on Nov 29 - Dec 12 2026, which the fit never saw.

| Region | Factor | Train days | Train before | Train after | Test days | Test before | Test after | Test ratio before | Test ratio after | Test big days before | Test big days after | Test MAE before | Test MAE after |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| Utah | 1.03 | 2206 | -2% | +0% | 373 | -21% | -19% | 7.7 | 7.9 | -22% | -20% | 1.69 | 1.67 |
| Colorado | 1.01 | 1977 | -1% | +0% | 355 | -24% | -23% | 8.5 | 8.6 | -15% | -15% | 1.66 | 1.67 |
| Wyoming | 0.93 | 1864 | +7% | +0% | 266 | -36% | -41% | 7.3 | 6.8 | +0% | +0% | 1.38 | 1.43 |
| Idaho+Montana | 1.07 | 4039 | -6% | +0% | 550 | -33% | -29% | 6.1 | 6.5 | -33% | -29% | 1.52 | 1.50 |
| California+Nevada | 0.87 | 1009 | +13% | +0% | 191 | +12% | -1% | 8.7 | 7.7 | +12% | -1% | 1.77 | 1.65 |
| Oregon+Washington | 0.97 | 2591 | +3% | +0% | 331 | -17% | -20% | 7.0 | 6.8 | -25% | -27% | 1.67 | 1.67 |
| Arizona+New Mexico | 1.04 | 339 | -3% | +0% | 64 | -32% | -29% | 4.8 | 5.0 | +38% | +42% | 1.53 | 1.52 |
| All West | 0.99 | 14049 | +1% | +0% | 2135 | -22% | -22% | 7.3 | 7.3 | -14% | -15% | 1.60 | 1.60 |

Before/after = our snow on snow days against the board target, as a percent (0% is right on). Ratio = our snow per inch of measured water (fresh 24-hour boards in Utah average about 11-13). Big days = days with 1" of water or more. MAE = mean absolute error per station-day, inches. Depth gain per inch of water on the test days, for comparison (settled snow): Utah 8.5, Colorado 8.2, Wyoming 7.6, Idaho+Montana 6.3, California+Nevada 7.2, Oregon+Washington 5.6, Arizona+New Mexico 4.9, All West 7.1

## Second test: winter 2024-25 (Dec-Mar), also never seen by the fit
| Region | Days | Before | After | Ratio before | Ratio after | Big days before | Big days after | MAE before | MAE after |
|---|---|---|---|---|---|---|---|---|---|
| Utah | 3098 | +4% | +6% | 10.0 | 10.2 | -2% | +1% | 1.93 | 1.97 |
| Colorado | 2356 | -8% | -7% | 10.8 | 10.8 | +9% | +10% | 1.80 | 1.81 |
| Wyoming | 2268 | +3% | -3% | 11.0 | 10.3 | +11% | +5% | 1.95 | 1.87 |
| Idaho+Montana | 5345 | -6% | +0% | 9.0 | 9.5 | -5% | -0% | 1.63 | 1.68 |
| California+Nevada | 1806 | +20% | +6% | 8.7 | 7.7 | +32% | +17% | 2.50 | 2.25 |
| Oregon+Washington | 4121 | -2% | -5% | 7.1 | 6.9 | -2% | -5% | 1.97 | 1.95 |
| Arizona+New Mexico | 363 | +11% | +15% | 11.5 | 11.8 | +21% | +25% | 1.93 | 2.01 |
| All West | 19385 | +0% | -0% | 9.0 | 8.9 | +5% | +4% | 1.90 | 1.89 |

## Winter 2025-26 by month, Utah
| Month | Days | Before | After |
|---|---|---|---|
| 2025-12 | 607 | +1% | +3% |
| 2026-01 | 571 | -15% | -13% |
| 2026-02 | 738 | +5% | +7% |
| 2026-03 | 290 | -4% | -2% |

## Utah by elevation, winter 2025-26
| Elevation | Days | Before | After |
|---|---|---|---|
| 0-8000 ft | 494 | -1% | +2% |
| 8000-9000 ft | 796 | -9% | -7% |
| 9000-20000 ft | 916 | +3% | +5% |

## Utah by day size, winter 2025-26 (measured water that day)
| Water | Days | Before | After |
|---|---|---|---|
| 0.1-0.3 in | 1141 | -7% | -5% |
| 0.3-0.6 in | 592 | +8% | +10% |
| 0.6-1.0 in | 302 | -2% | +0% |
| 1.0-9 in | 171 | -11% | -9% |

Snow on dry days (per station-day, Utah, test): before 0.08 in, after 0.08 in.
