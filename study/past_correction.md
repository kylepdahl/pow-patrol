# Measured-water correction for past days

Builds compared: correction off vs on, NBM cycle 2026-12-13T12Z, run 2026-12-13T17:27Z.

Past days scale the model's snow by measured SNOTEL water / model water at the nearest station (3-day window, at most 2.5 times up; down to 0.85, or 0.6 when the station measured almost nothing). Last 48 hours = 2026-12-11 and 2026-12-12.

## Utah ski areas

| Area | 48 h before | 48 h after | 15 days before | 15 days after |
|---|---|---|---|---|
| Alta | 7.9" | 10.7" | 31.4" | 37.9" |
| Beaver Mountain | 3.6" | 9.1" | 24.8" | 37.9" |
| Brian Head | 0.0" | 0.0" | 11.9" | 16.7" |
| Brighton | 6.7" | 5.7" | 26.1" | 27.8" |
| Cherry Peak | 3.5" | 8.7" | 16.1" | 23.4" |
| Deer Valley | 3.0" | 3.4" | 15.6" | 20.9" |
| Eagle Point | 0.0" | 0.0" | 11.3" | 16.5" |
| Park City | 4.4" | 4.8" | 18.5" | 24.4" |
| Powder Mountain | 3.9" | 3.9" | 22.3" | 23.0" |
| Snowbasin | 3.9" | 3.9" | 18.0" | 18.0" |
| Snowbird | 8.4" | 11.7" | 34.0" | 40.9" |
| Snowland | 0.9" | 0.9" | 16.1" | 19.0" |
| Soldier Hollow | 0.8" | 0.9" | 2.1" | 2.0" |
| Solitude | 7.1" | 6.1" | 26.2" | 28.0" |
| Sundance | 1.4" | 1.3" | 15.7" | 14.0" |
| Wasatch Peaks Ranch | 4.8" | 9.9" | 18.9" | 30.3" |
| Woodward | 7.1" | 9.0" | 10.7" | 16.8" |

Factors used at each Utah ski area, last 4 days:

| Area | 2026-12-09 | 2026-12-10 | 2026-12-11 | 2026-12-12 |
|---|---|---|---|---|
| Alta | - | 0.87 | 1.38 | 1.38 |
| Beaver Mountain | - | 1.87 | 2.50 | 2.50 |
| Brian Head | - | - | - | - |
| Brighton | - | 1.11 | 0.85 | 0.85 |
| Cherry Peak | - | 1.87 | 2.50 | 2.50 |
| Deer Valley | - | 1.54 | 1.29 | 0.97 |
| Eagle Point | - | - | - | - |
| Park City | - | 1.54 | 1.29 | 0.97 |
| Powder Mountain | - | - | - | - |
| Snowbasin | - | - | - | - |
| Snowbird | - | 0.87 | 1.38 | 1.38 |
| Snowland | - | - | - | - |
| Soldier Hollow | - | - | 1.54 | 0.85 |
| Solitude | - | 1.11 | 0.85 | 0.85 |
| Sundance | - | - | 1.54 | 0.85 |
| Wasatch Peaks Ranch | - | 0.85 | 2.03 | 2.03 |
| Woodward | - | 1.50 | 1.40 | 1.23 |

## How much totals moved, ski areas by state (15 days)

| State | Areas | Before | After | Change |
|---|---|---|---|---|
| CO | 29 | 405" | 524" | +29% |
| BC | 34 | 355" | 355" | +0% |
| UT | 17 | 320" | 398" | +24% |
| CA | 18 | 213" | 216" | +1% |
| QC | 56 | 211" | 211" | +0% |
| WY | 11 | 206" | 257" | +24% |
| AK | 9 | 196" | 189" | -4% |
| ID | 17 | 144" | 178" | +24% |
| OR | 8 | 143" | 182" | +28% |
| WA | 12 | 134" | 182" | +36% |
| MT | 14 | 123" | 180" | +47% |
| AB | 21 | 113" | 113" | +0% |
| NL | 2 | 56" | 56" | +0% |
| NV | 3 | 38" | 41" | +8% |
| ON | 28 | 32" | 32" | +0% |
| NS | 4 | 31" | 31" | +0% |
| NM | 6 | 21" | 26" | +21% |
| AZ | 1 | 16" | 26" | +68% |
| SK | 2 | 15" | 15" | +0% |
| MN | 19 | 12" | 12" | +0% |
| NH | 26 | 12" | 12" | +0% |
| NY | 30 | 11" | 11" | +0% |
| VT | 25 | 11" | 11" | +0% |
| NT | 1 | 9" | 9" | +0% |
| YT | 1 | 9" | 9" | +0% |
| NB | 5 | 9" | 9" | +0% |
| MI | 24 | 8" | 8" | +0% |
| SD | 1 | 7" | 11" | +51% |
| ME | 20 | 7" | 7" | +0% |
| NC | 5 | 7" | 7" | +0% |
| WI | 24 | 5" | 5" | +0% |
| WV | 5 | 4" | 4" | +0% |
| PA | 28 | 3" | 3" | +0% |
| TN | 1 | 1" | 1" | +0% |
| MD | 1 | 1" | 1" | +0% |
| IL | 4 | 0" | 0" | +0% |
| ND | 2 | 0" | 0" | +0% |

## Station factors

1037 places got factors; station-days 10229; median 1.30, 10th 0.85, 90th 2.50.

Utah SNOTEL stations, last 4 days:

| Station | 2026-12-09 | 2026-12-10 | 2026-12-11 | 2026-12-12 |
|---|---|---|---|---|
| Temple Fork | - | 2.31 | 2.50 | 2.50 |
| Cascade Mountain | - | - | - | - |
| Farmington Lower | - | 0.85 | 2.03 | 2.03 |
| Lightning Ridge | - | 1.11 | 1.05 | 1.05 |
| Gutz Peak | - | - | - | - |
| Gardner Peak | - | - | - | - |
| Timberline | - | - | - | - |
| Usu Doc Daniel | - | 2.50 | 2.50 | 2.50 |
| Jones Corral | - | - | - | - |
| Tony Grove RS | - | 1.76 | 2.50 | 2.50 |
| Garden City Summit | - | 2.50 | 2.50 | 2.50 |
| Klondike Narrows | - | 1.87 | 2.50 | 2.50 |
| Lakefork #3 | - | - | - | - |
| Spirit Lk | - | - | - | - |
| Lost Creek Resv | - | 0.91 | 1.54 | 1.54 |
| Burts Miller Ranch | - | 0.85 | 0.60 | 0.60 |
| Kilfoil Creek | - | 0.85 | 1.15 | 1.15 |
| Oak Creek | - | - | - | - |
| Panguitch Lake RS | - | - | - | - |
| Fish Lake Utah | - | - | - | - |
| George Creek | - | 0.85 | 0.85 | 0.60 |
| Buckboard Flat | - | - | - | - |
| Brian Head | - | - | - | - |
| Box Springs | - | - | - | - |
| Blacks Fork Jct | - | 2.50 | 2.50 | 2.50 |
| EF Blacks Fork GS | - | 0.85 | 1.05 | 1.05 |
| Wolf Creek Peak | - | - | 1.61 | 1.29 |
| Gooseberry RS Up | - | - | - | - |
| Buck Pasture | - | 2.50 | 1.43 | 1.43 |
| Yankee Reservoir | - | - | - | - |
| Bevans Cabin | - | - | 2.50 | 2.50 |
| Lasal Mountain-Lower | - | - | - | - |
| Huntington Horse | - | - | - | - |
| Rees Flat | - | - | - | - |
| GBRC HQ | - | - | - | - |
| GBRC Meadows | - | - | - | - |
| Hobble Creek | - | - | - | - |
| Mt Baldy | - | 0.85 | 0.85 | 0.85 |
| Redden Mine Lwr | - | - | 0.95 | 0.95 |
| Thistle Flat | - | - | - | - |
| Upper Joes Valley | - | - | - | - |
| Wrigley Creek | - | 2.50 | 2.50 | 2.50 |
| Corral | - | - | - | - |
| Takka Wiiya | - | - | - | - |
| Suu Ranch | - | - | - | - |
| Sunflower Flat | - | - | - | - |
| Lonesome Beaver | - | - | - | - |
| Mt Pennell | - | - | - | - |
| Bobs Hollow | - | - | - | - |
| Santaquin Meadows | - | - | 2.50 | 1.82 |
| Powder Mountain | - | - | - | - |
| Gold Basin | - | - | - | - |
| Atwater | - | 1.20 | 2.10 | 2.10 |
| Rockwood GS | - | - | - | - |
| Mill Creek Canyon | - | 1.60 | 1.45 | 1.29 |
| Elk Ridge | - | - | - | - |
| Clarkston Mountain | - | - | - | - |
| Spectacle Lake | - | - | - | - |
| Beaver Dams | - | - | - | - |
| Beaver Divide | - | - | 0.85 | 0.85 |
| Ben Lomond Peak | - | 1.33 | 2.22 | 2.22 |
| Ben Lomond Trail | - | 0.85 | 1.67 | 1.67 |
| Big Flat | - | - | - | - |
| Black Flat-U.M. Ck | - | 1.00 | 1.00 | 1.00 |
| Box Creek | - | - | - | - |
| Brighton | - | 1.11 | 0.85 | 0.85 |
| Brown Duck | - | - | - | - |
| Buck Flat | - | 0.85 | 1.11 | 1.11 |
| Bug Lake | - | 0.85 | 1.11 | 1.11 |
| Camp Jackson | - | - | - | - |
| Castle Valley | - | - | - | - |
| Chalk Creek #1 | - | 0.85 | 0.85 | 0.60 |
| Chalk Creek #2 | - | 2.50 | 1.72 | 1.38 |
| Chepeta | - | - | - | - |
| Clear Creek #1 | - | - | 1.54 | 1.54 |
| Clear Creek #2 | - | - | 2.00 | 2.00 |
| Currant Creek | - | - | 0.85 | 0.85 |
| Daniels-Strawberry | - | - | - | - |
| Dills Camp | - | 0.85 | 0.85 | 0.85 |
| Donkey Reservoir | - | - | - | - |
| Dry Bread Pond | - | 2.11 | 1.50 | 1.50 |
| East Willow Creek | - | - | - | - |
| Farmington | - | 2.50 | 2.50 | 2.50 |
| Farnsworth Lake | - | - | - | - |
| Five Points Lake | - | - | - | - |
| Gooseberry RS | - | - | - | - |
| Lakefork Basin | - | 2.50 | 1.67 | 1.67 |
| Harris Flat | - | - | - | - |
| Hayden Fork | - | 1.50 | 1.85 | 1.85 |
| Hewinta | - | 0.85 | 1.67 | 1.67 |
| Hickerson Park | - | - | - | - |
| Hole-in-Rock | - | - | - | - |
| Horse Ridge | - | 0.85 | 1.43 | 1.43 |
| Wilbur Bench | - | - | - | - |
| Kimberly Mine | - | - | - | - |
| Kings Cabin | - | - | - | - |
| Kolob | - | - | - | - |
| Lakefork #1 | - | - | - | - |
| Lasal Mountain | - | - | - | - |
| Lily Lake | - | 1.33 | 1.25 | 1.25 |
| Little Bear | - | 0.85 | 0.91 | 0.91 |
| Little Grassy | - | - | - | - |
| Long Flat | - | - | - | - |
| Long Valley Jct | - | - | - | - |
| Lookout Peak | - | 2.17 | 1.62 | 1.62 |
| Mammoth-Cottonwood | - | - | - | - |
| Merchant Valley | - | - | - | - |
| Midway Valley | - | - | - | - |
| Mill-D North | - | 1.30 | 1.21 | 1.21 |
| Mining Fork | - | - | - | - |
| Monte Cristo | - | 1.92 | 2.31 | 2.31 |
| Mosby Mtn. | - | - | - | - |
| Parleys Summit | - | 1.50 | 1.40 | 1.23 |
| Payson R.S. | - | - | 2.50 | 2.14 |
| Pickle Keg | - | - | - | - |
| Pine Creek | - | - | - | - |
| Red Pine Ridge | - | - | 2.50 | 2.50 |
| Rock Creek | - | - | - | - |
| Rocky Basin-Settleme | - | - | 2.14 | 2.14 |
| Seeley Creek | - | - | - | - |
| Smith  Morehouse | - | 0.60 | 0.85 | 0.85 |
| Snowbird | - | 0.87 | 1.38 | 1.38 |
| Steel Creek Park | - | 2.00 | 2.50 | 2.50 |
| Strawberry Divide | - | - | - | - |
| Thaynes Canyon | - | 1.54 | 1.29 | 0.97 |
| Timpanogos Divide | - | - | 1.54 | 0.85 |
| Tony Grove Lake | - | 2.50 | 2.50 | 2.50 |
| Trial Lake | - | 2.31 | 1.56 | 1.56 |
| Trout Creek | - | - | - | - |
| Vernon Creek | - | - | - | - |
| Webster Flat | - | - | - | - |
| Parleys Upper | - | 1.43 | 1.20 | 1.20 |
| White River #1 | - | - | - | - |
| Widtsoe #3 | - | - | - | - |
| Hardscrabble | - | 2.14 | 1.69 | 1.69 |
| Dry Fork | - | - | 2.50 | 2.50 |
| Agua Canyon | - | - | - | - |
| Parrish Creek | - | 2.41 | 2.14 | 2.00 |
| Louis Meadow | - | 1.48 | 0.90 | 0.90 |
| Clayton Springs | - | - | - | - |
| Bear River RS | - | 0.60 | 1.11 | 1.11 |
