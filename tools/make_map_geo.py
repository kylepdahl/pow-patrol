#!/usr/bin/env python3
"""Rebuild map_geo.json: land, state/province/country outlines, state labels and towns for the snow map page
(map.html), in plain longitude/latitude so MapLibre can draw them.

Sources, both Natural Earth 1:50m and public domain (naturalearthdata.com, "free to use in any type of project"):
https://raw.githubusercontent.com/nvkelso/natural-earth-vector/master/geojson/ne_50m_admin_1_states_provinces.geojson
https://raw.githubusercontent.com/nvkelso/natural-earth-vector/master/geojson/ne_50m_admin_0_countries.geojson
Towns are our own short list below, with rounded city-centre coordinates.
Usage: python3 tools/make_map_geo.py ne_50m_admin_1_states_provinces.geojson ne_50m_admin_0_countries.geojson
Only run this by hand when the outlines need to change; the output is committed."""
import json, os, sys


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
          ('Anchorage', 61.22, -149.90, 1), ('Fairbanks', 64.84, -147.72, 1), ('Juneau', 58.30, -134.42, 1),
          ('Girdwood', 60.94, -149.17, 2), ('Valdez', 61.13, -146.35, 2), ('Haines', 59.24, -135.44, 2), ('Whitehorse', 60.72, -135.06, 2),
          ('Portland ME', 43.66, -70.26, 2), ('Pittsburgh', 40.44, -79.99, 2), ('Marquette', 46.55, -87.40, 2)]

BOX = (-180.0, 15.0, -50.0, 72.0)   # west, south, east, north: everything the map can show, Alaska included
TOL = 0.015                         # degrees; about 1.5 km, finer than the 1:50m source needs at our zooms


def simplify(pts, tol):
    """Douglas-Peucker on a list of [lon, lat]."""
    if len(pts) < 3:
        return pts
    keep = [False] * len(pts)
    keep[0] = keep[-1] = True
    stack = [(0, len(pts) - 1)]
    while stack:
        a, b = stack.pop()
        ax, ay = pts[a]; bx, by = pts[b]
        dx, dy = bx - ax, by - ay
        L = (dx * dx + dy * dy) ** .5 or 1e-12
        best, bi = 0, -1
        for i in range(a + 1, b):
            px, py = pts[i]
            d = abs(dy * (px - ax) - dx * (py - ay)) / L
            if d > best:
                best, bi = d, i
        if best > tol:
            keep[bi] = True
            stack += [(a, bi), (bi, b)]
    return [p for p, k in zip(pts, keep) if k]


def rings(geom):
    polys = geom['coordinates'] if geom['type'] == 'MultiPolygon' else [geom['coordinates']]
    for poly in polys:
        yield poly


def inbox(ring):
    xs = [p[0] for p in ring]; ys = [p[1] for p in ring]
    return max(xs) > BOX[0] and min(xs) < BOX[2] and max(ys) > BOX[1] and min(ys) < BOX[3]


def clean(ring, closed=True):
    ring = [p[:2] for p in ring]
    if ring[0] == ring[-1] and len(ring) > 3:   # closed ring: split at the point farthest from the start
        x0, y0 = ring[0]
        m = max(range(len(ring)), key=lambda i: (ring[i][0] - x0) ** 2 + (ring[i][1] - y0) ** 2)
        ring = simplify(ring[:m + 1], TOL)[:-1] + simplify(ring[m:], TOL)
    else:
        ring = simplify(ring, TOL)
    r = [[round(x, 3), round(y, 3)] for x, y in ring]
    out = [p for i, p in enumerate(r) if i == 0 or p != r[i - 1]]
    return out if len(out) >= (4 if closed else 2) else None


def main(a1, a0):
    feats = []
    countries = json.load(open(a0))['features']
    for f in countries:
        for poly in rings(f['geometry']):
            if not inbox(poly[0]):
                continue
            rs = [r for r in (clean(r) for r in poly) if r]
            if rs:
                feats.append({'type': 'Feature', 'properties': {'k': 'land'}, 'geometry': {'type': 'Polygon', 'coordinates': rs}})
            outer = clean(poly[0], False)
            if outer:   # country outline (coast and borders), drawn stronger than state lines
                feats.append({'type': 'Feature', 'properties': {'k': 'nation'}, 'geometry': {'type': 'LineString', 'coordinates': outer}})
    for f in json.load(open(a1))['features']:
        p = f['properties']
        if p.get('adm0_a3') not in ('USA', 'CAN'):
            continue
        for poly in rings(f['geometry']):
            if inbox(poly[0]):
                r = clean(poly[0], False)
                if r:
                    feats.append({'type': 'Feature', 'properties': {'k': 'state'}, 'geometry': {'type': 'LineString', 'coordinates': r}})
        lo, la = p.get('longitude'), p.get('latitude')
        if lo is not None and BOX[0] < lo < BOX[2] and BOX[1] < la < BOX[3] and p.get('name'):
            feats.append({'type': 'Feature', 'properties': {'k': 'statename', 'n': p['name'].upper()},
                          'geometry': {'type': 'Point', 'coordinates': [round(lo, 3), round(la, 3)]}})
    for n, la, lo, t in CITIES:
        feats.append({'type': 'Feature', 'properties': {'k': 'town', 'n': n, 't': t},
                      'geometry': {'type': 'Point', 'coordinates': [lo, la]}})
    path = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'map_geo.json')
    json.dump({'type': 'FeatureCollection', 'features': feats,
               'source': 'Natural Earth 1:50m countries, states and provinces (public domain)'},
              open(path, 'w'), separators=(',', ':'))
    print(path, os.path.getsize(path), 'bytes,', len(feats), 'features')


if __name__ == '__main__':
    main(*sys.argv[1:3])
