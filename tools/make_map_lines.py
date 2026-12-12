#!/usr/bin/env python3
"""Rebuild map_lines.json: state and province outlines for the snow map, in the snow map's pixel space.

Source: Natural Earth 1:50m admin-1 states and provinces (public domain, naturalearthdata.com), e.g.
https://raw.githubusercontent.com/nvkelso/natural-earth-vector/master/geojson/ne_50m_admin_1_states_provinces.geojson
plus Natural Earth 1:50m admin-0 countries (public domain) for the neighbours that file leaves out (Mexico, Cuba...):
https://raw.githubusercontent.com/nvkelso/natural-earth-vector/master/geojson/ne_50m_admin_0_countries.geojson
Usage: python3 tools/make_map_lines.py ne_50m_admin_1_states_provinces.geojson ne_50m_admin_0_countries.geojson

Points are projected onto NOAA's NBM CONUS grid (Lambert conformal, sphere radius 6371200 m, tangent at 25N,
centre longitude 265E, 2539.703 m cells, first point 19.229N 233.7234E, 2345 x 1597 points), then scaled down
by F and flipped so north is up, the same way build_forecast.py writes snowmap.png. Only run this by hand when
the outlines need to change; the output is committed."""
import json, math, os, sys

R, LAT1, LOV, D = 6371200.0, math.radians(25), 265.0, 2539.703
NI, NJ, F = 2345, 1597, 3
N = math.sin(LAT1)
K = math.cos(LAT1) * math.tan(math.pi / 4 + LAT1 / 2) ** N / N


def xy(la, lo):
    rho = R * K / math.tan(math.pi / 4 + math.radians(la) / 2) ** N
    th = N * math.radians(((lo - LOV + 180) % 360) - 180)
    return rho * math.sin(th), -rho * math.cos(th)


X0, Y0 = xy(19.229, 233.7234)


def px(lo, la):
    x, y = xy(la, lo)
    return round((x - X0) / D / F * 2) / 2, round((NJ - 1 - (y - Y0) / D) / F * 2) / 2


# Towns for orientation: (name, lat, lon, tier). Tier 1 shows at every zoom, tier 2 once zoomed in to a few states.
CITIES = [('Seattle', 47.61, -122.33, 1), ('Portland', 45.52, -122.68, 1), ('San Francisco', 37.77, -122.42, 1),
          ('Los Angeles', 34.05, -118.24, 1), ('Salt Lake City', 40.76, -111.89, 1), ('Denver', 39.74, -104.99, 1),
          ('Boise', 43.62, -116.20, 1), ('Phoenix', 33.45, -112.07, 1), ('Albuquerque', 35.08, -106.65, 1),
          ('Reno', 39.53, -119.81, 1), ('Spokane', 47.66, -117.43, 1), ('Missoula', 46.87, -113.99, 1),
          ('Bozeman', 45.68, -111.04, 1), ('Las Vegas', 36.17, -115.14, 1), ('Sacramento', 38.58, -121.49, 1),
          ('Vancouver', 49.28, -123.12, 1), ('Calgary', 51.05, -114.07, 1), ('Minneapolis', 44.98, -93.27, 1),
          ('Chicago', 41.88, -87.63, 1), ('Detroit', 42.33, -83.05, 1), ('New York', 40.71, -74.01, 1),
          ('Boston', 42.36, -71.06, 1), ('Montreal', 45.50, -73.57, 1), ('Burlington', 44.48, -73.21, 1),
          ('Dallas', 32.78, -96.80, 1), ('Kansas City', 39.10, -94.58, 1), ('Atlanta', 33.75, -84.39, 1),
          ('Provo', 40.23, -111.66, 2), ('Ogden', 41.22, -111.97, 2), ('Park City', 40.65, -111.50, 2),
          ('Logan', 41.74, -111.83, 2), ('St. George', 37.10, -113.58, 2), ('Moab', 38.57, -109.55, 2),
          ('Cedar City', 37.68, -113.06, 2), ('Jackson', 43.48, -110.76, 2), ('Idaho Falls', 43.49, -112.03, 2),
          ('Ketchum', 43.68, -114.36, 2), ('Whitefish', 48.41, -114.34, 2), ('Helena', 46.59, -112.04, 2),
          ('Bend', 44.06, -121.31, 2), ('Eugene', 44.05, -123.09, 2), ('Medford', 42.33, -122.87, 2),
          ('Wenatchee', 47.42, -120.31, 2), ('Truckee', 39.33, -120.18, 2), ('South Lake Tahoe', 38.94, -119.98, 2),
          ('Mammoth Lakes', 37.65, -118.97, 2), ('Fresno', 36.74, -119.79, 2), ('Big Bear Lake', 34.24, -116.91, 2),
          ('Flagstaff', 35.20, -111.65, 2), ('Taos', 36.41, -105.57, 2), ('Durango', 37.28, -107.88, 2),
          ('Aspen', 39.19, -106.82, 2), ('Vail', 39.64, -106.37, 2), ('Steamboat Springs', 40.48, -106.83, 2),
          ('Fort Collins', 40.59, -105.08, 2), ('Colorado Springs', 38.83, -104.82, 2), ('Grand Junction', 39.06, -108.55, 2),
          ('Casper', 42.85, -106.33, 2), ('Cody', 44.53, -109.06, 2), ('Rapid City', 44.08, -103.23, 2),
          ('Lake Placid', 44.28, -73.98, 2), ('Albany', 42.65, -73.76, 2), ('Concord', 43.21, -71.54, 2),
          ('Portland ME', 43.66, -70.26, 2), ('Pittsburgh', 40.44, -79.99, 2), ('Marquette', 46.55, -87.40, 2)]


def main(admin1, admin0):
    feats = [f for f in json.load(open(admin1))['features'] if f['properties'].get('iso_a2') in ('US', 'CA')]
    feats += [f for f in json.load(open(admin0))['features'] if f['properties'].get('ISO_A2') in ('MX', 'CU', 'BS', 'GT', 'BZ')]
    w, h = NI / F, NJ / F
    out = []
    for f in feats:
        g = f['geometry']
        polys = g['coordinates'] if g['type'] == 'MultiPolygon' else [g['coordinates']]
        for poly in polys:
            for ring in poly:
                pts = []
                for lo, la in ring:
                    p = px(lo, la)
                    if not pts or p != pts[-1]:
                        pts.append(p)
                xs, ys = [p[0] for p in pts], [p[1] for p in pts]
                if len(pts) < 3 or max(xs) < -40 or min(xs) > w + 40 or max(ys) < -40 or min(ys) > h + 40:
                    continue   # off the map
                out.append('M' + 'L'.join(f'{x:g} {y:g}' for x, y in pts) + 'Z')
    cities = [[n, *px(lo, la), t] for n, la, lo, t in CITIES]
    res = {'cities': cities, 'source': 'Natural Earth 1:50m states, provinces and countries (public domain)', 'w': round(w, 2), 'h': round(h, 2), 'f': F, 'd': ''.join(out)}
    path = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'map_lines.json')
    json.dump(res, open(path, 'w'), separators=(',', ':'))
    print('rings', len(out), 'bytes', os.path.getsize(path))


if __name__ == '__main__':
    main(sys.argv[1], sys.argv[2])
