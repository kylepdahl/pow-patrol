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
    res = {'source': 'Natural Earth 1:50m states, provinces and countries (public domain)', 'w': round(w, 2), 'h': round(h, 2), 'f': F, 'd': ''.join(out)}
    path = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'map_lines.json')
    json.dump(res, open(path, 'w'), separators=(',', ':'))
    print('rings', len(out), 'bytes', os.path.getsize(path))


if __name__ == '__main__':
    main(sys.argv[1], sys.argv[2])
