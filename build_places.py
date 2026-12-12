#!/usr/bin/env python3
"""Build places.json: every US/Canada ski area (OpenStreetMap, ODbL), every active SNOTEL station
(NRCS, public domain) and a few hand-placed backcountry zones. Run occasionally, not on every deploy.

  python build_places.py fetch    # download raw OSM + SNOTEL lists
  python build_places.py build    # assemble places.json (adds state + elevation, cached in places_cache.json)
"""
import json, math, os, re, sys, time
import requests

HERE = os.path.dirname(os.path.abspath(__file__))
UA = {'User-Agent': 'powpatrol-build/1.0'}
J = lambda p: os.path.join(HERE, p)
BAD = re.compile(r'terrain park|tubing|biathlon|nordic|cross.?country|\bxc\b|snow ?park|sledd|toboggan|ski jump|ski school|rental|snowshoe trail|trail|\bpark$|skate|ice |non-motorized|recreation (area|site)|demonstration|snowmobile|dog|fat ?bike|training area|avalanche (safety|education)|golf course|\(closed\)|skeet club|conservation area|snow play|ski de fond|ski touring|outdoor center|stewardship center|environmental center|school forest|^adventure center$|adventure company', re.I)

STATE_ABBR = {'Alabama': 'AL', 'Alaska': 'AK', 'Arizona': 'AZ', 'Arkansas': 'AR', 'California': 'CA', 'Colorado': 'CO', 'Connecticut': 'CT',
 'Delaware': 'DE', 'Florida': 'FL', 'Georgia': 'GA', 'Hawaii': 'HI', 'Idaho': 'ID', 'Illinois': 'IL', 'Indiana': 'IN', 'Iowa': 'IA', 'Kansas': 'KS',
 'Kentucky': 'KY', 'Louisiana': 'LA', 'Maine': 'ME', 'Maryland': 'MD', 'Massachusetts': 'MA', 'Michigan': 'MI', 'Minnesota': 'MN', 'Mississippi': 'MS',
 'Missouri': 'MO', 'Montana': 'MT', 'Nebraska': 'NE', 'Nevada': 'NV', 'New Hampshire': 'NH', 'New Jersey': 'NJ', 'New Mexico': 'NM', 'New York': 'NY',
 'North Carolina': 'NC', 'North Dakota': 'ND', 'Ohio': 'OH', 'Oklahoma': 'OK', 'Oregon': 'OR', 'Pennsylvania': 'PA', 'Rhode Island': 'RI',
 'South Carolina': 'SC', 'South Dakota': 'SD', 'Tennessee': 'TN', 'Texas': 'TX', 'Utah': 'UT', 'Vermont': 'VT', 'Virginia': 'VA', 'Washington': 'WA',
 'West Virginia': 'WV', 'Wisconsin': 'WI', 'Wyoming': 'WY', 'Alberta': 'AB', 'British Columbia': 'BC', 'Manitoba': 'MB', 'New Brunswick': 'NB',
 'Newfoundland and Labrador': 'NL', 'Nova Scotia': 'NS', 'Ontario': 'ON', 'Prince Edward Island': 'PE', 'Quebec': 'QC', 'Québec': 'QC', 'Saskatchewan': 'SK',
 'Yukon': 'YT', 'Northwest Territories': 'NT', 'Nunavut': 'NU'}


def tz_for(lat, lon, st):
    if st in ('AK',):
        return 'America/Anchorage'
    if st == 'HI':
        return 'Pacific/Honolulu'
    if st in ('CA', 'OR', 'WA', 'NV', 'BC', 'YT'):
        return 'America/Los_Angeles'
    if st in ('UT', 'CO', 'WY', 'MT', 'NM', 'AZ', 'AB', 'NT'):
        return 'America/Denver'
    if st == 'ID':
        return 'America/Los_Angeles' if lat > 46 else 'America/Denver'
    if st in ('MN', 'WI', 'IA', 'IL', 'MO', 'ND', 'SD', 'NE', 'KS', 'OK', 'TX', 'AR', 'LA', 'MS', 'AL', 'MB', 'SK'):
        return 'America/Chicago'
    return 'America/New_York'


def fetch():
    q = '''[out:json][timeout:180];
(area["ISO3166-1"="US"];area["ISO3166-1"="CA"];)->.a;
(way["landuse"="winter_sports"]["name"](area.a);relation["landuse"="winter_sports"]["name"](area.a););
out center tags;'''
    r = requests.post('https://overpass-api.de/api/interpreter', data={'data': q}, headers=UA, timeout=240)
    r.raise_for_status()
    open(J('osm_raw.json'), 'w').write(r.text)
    r = requests.get('https://wcc.sc.egov.usda.gov/awdbRestApi/services/v1/stations',
                     params={'networkCds': 'SNTL', 'activeOnly': 'true', 'elements': 'SNWD'}, timeout=120)
    r.raise_for_status()
    open(J('snotel_raw.json'), 'w').write(r.text)


def km(a, b):
    dx = math.radians(b[1] - a[1]) * math.cos(math.radians(a[0]))
    dy = math.radians(b[0] - a[0])
    return 6371 * math.hypot(dx, dy)


def slug(s):
    return re.sub(r'[^a-z0-9]+', '-', s.lower()).strip('-')


def clean_name(n):
    n = re.sub(r'\s+(Ski Area|Ski Resort|Ski Hill|Resort)$', '', n.strip(), flags=re.I) if len(n) > 14 else n.strip()
    return n


def cached(cache, key, fn):
    if key not in cache:
        try:
            cache[key] = fn()
        except Exception as e:
            print('  lookup failed', key, e, file=sys.stderr)
            cache[key] = None
        time.sleep(0.05)
    return cache[key]


_STATES = None


def state_of(lat, lon):
    """US state / Canadian province from Natural Earth admin-1 polygons (public domain), point-in-polygon."""
    global _STATES
    if _STATES is None:
        path = J('ne_admin1.geojson')
        if not os.path.exists(path):
            r = requests.get('https://raw.githubusercontent.com/nvkelso/natural-earth-vector/master/geojson/ne_50m_admin_1_states_provinces.geojson', timeout=120)
            r.raise_for_status()
            open(path, 'w').write(r.text)
        _STATES = []
        for f in json.load(open(path))['features']:
            pr = f['properties']
            if pr['admin'] not in ('United States of America', 'Canada'):
                continue
            g = f['geometry']
            polys = g['coordinates'] if g['type'] == 'MultiPolygon' else [g['coordinates']]
            for poly in polys:
                xs = [p[0] for p in poly[0]]; ys = [p[1] for p in poly[0]]
                _STATES.append((min(xs), max(xs), min(ys), max(ys), poly, pr['postal']))

    def inside(ring, x, y):
        c = False
        j = len(ring) - 1
        for i in range(len(ring)):
            xi, yi = ring[i][0], ring[i][1]
            xj, yj = ring[j][0], ring[j][1]
            if (yi > y) != (yj > y) and x < (xj - xi) * (y - yi) / (yj - yi) + xi:
                c = not c
            j = i
        return c
    best, bd = None, 1e9
    for x0, x1, y0, y1, poly, code in _STATES:
        if x0 <= lon <= x1 and y0 <= lat <= y1 and inside(poly[0], lon, lat) and not any(inside(h, lon, lat) for h in poly[1:]):
            return code
        d = (((x0 + x1) / 2 - lon) ** 2 + ((y0 + y1) / 2 - lat) ** 2)
        if d < bd:
            best, bd = code, d
    return best if bd < 4 else None   # points just off the 50m coastline: nearest state within ~2 degrees


_TILES = {}


def elev_ft(lat, lon, z=10):
    """Ground elevation from AWS open terrain tiles (Terrarium PNG: metres = R*256 + G + B/256 - 32768)."""
    from io import BytesIO
    from PIL import Image
    n = 2 ** z
    x = (lon + 180) / 360 * n
    y = (1 - math.asinh(math.tan(math.radians(lat))) / math.pi) / 2 * n
    tx, ty = int(x), int(y)
    if (tx, ty) not in _TILES:
        r = requests.get(f'https://s3.amazonaws.com/elevation-tiles-prod/terrarium/{z}/{tx}/{ty}.png', headers=UA, timeout=30)
        r.raise_for_status()
        _TILES[(tx, ty)] = Image.open(BytesIO(r.content)).convert('RGB')
    R, G, B = _TILES[(tx, ty)].getpixel((int((x - tx) * 256) % 256, int((y - ty) * 256) % 256))
    return round((R * 256 + G + B / 256 - 32768) * 3.28084)


def build():
    cache = json.load(open(J('places_cache.json'))) if os.path.exists(J('places_cache.json')) else {}
    save = lambda: json.dump(cache, open(J('places_cache.json'), 'w'))
    curated = json.load(open(J('points_src.json')))
    places = []

    # hand-placed points first (curated resort names/points beat OSM centroids)
    cur = []
    for key, reg in list(curated['regions'].items()) + [('backcountry', curated['backcountry'])]:
        for r in reg['resorts']:
            cur.append((r, 'z' if key == 'backcountry' else 'r', reg['tz']))
    osm = json.load(open(J('osm_raw.json')))['elements']
    seen = []
    for e in osm:
        t = e['tags']
        if BAD.search(t['name']):
            continue
        c = e.get('center') or {}
        if 'lat' not in c:
            continue
        pt = (c['lat'], c['lon'])
        if any(km(pt, s) < 6 and (slug(t['name'])[:6] == slug(n)[:6] or km(pt, s) < 1.5) for s, n in seen):
            continue
        seen.append((pt, t['name']))
    # drop OSM entries near a curated resort
    items = []
    for r, kind, tz in cur:
        items.append({'name': r['name'], 'k': kind, 'la': r['lat'], 'lo': r['lon'], 'e': round(r['elev'] * 3.28084), 'tz': tz, 'cur': True})
    for pt, name in seen:
        if any(km(pt, (c['la'], c['lo'])) < 8 for c in items if c['k'] == 'r'):
            continue
        items.append({'name': clean_name(name), 'k': 'r', 'la': round(pt[0], 4), 'lo': round(pt[1], 4), 'e': None, 'tz': None})
    for s in json.load(open(J('snotel_raw.json'))):
        if s['networkCode'] != 'SNTL':
            continue
        items.append({'name': s['name'], 'k': 's', 'la': round(s['latitude'], 4), 'lo': round(s['longitude'], 4), 'e': round(s['elevation']),
                      'st': s['stateCode'], 'tz': None, 'tri': s['stationTriplet']})
    print('items', len(items), file=sys.stderr)
    # state (offline) + elevation (threaded) for items that lack them
    from concurrent.futures import ThreadPoolExecutor
    def need_el(it):
        key = f'el:{it["la"]:.3f},{it["lo"]:.3f}'
        return key, it
    todo = [it for it in items if it['e'] is None and f'el:{it["la"]:.3f},{it["lo"]:.3f}' not in cache]
    def getel(it):
        try:
            return f'el:{it["la"]:.3f},{it["lo"]:.3f}', elev_ft(it['la'], it['lo'])
        except Exception as e:
            return f'el:{it["la"]:.3f},{it["lo"]:.3f}', None
    with ThreadPoolExecutor(8) as ex:
        for k, v in ex.map(getel, todo):
            cache[k] = v
    save()
    for n, it in enumerate(items):
        if it.get('st') is None:
            key = f'st:{it["la"]:.3f},{it["lo"]:.3f}'
            it['st'] = cached(cache, key, lambda: state_of(it['la'], it['lo']))
        if it['e'] is None:
            key = f'el:{it["la"]:.3f},{it["lo"]:.3f}'
            it['e'] = cached(cache, key, lambda: elev_ft(it['la'], it['lo']))
        if n % 50 == 0:
            save(); print(n, file=sys.stderr)
    save()
    used = set()
    out = []
    for it in items:
        st = it.get('st')
        if it['k'] != 'z' and st is None:
            continue
        tz = it['tz'] or tz_for(it['la'], it['lo'], st)
        base = ('snotel-' + it['tri'].split(':')[0] + '-' + slug(st or '')) if it['k'] == 's' else slug(it['name']) + '-' + slug(st or 'us')
        pid, i = base, 2
        while pid in used:
            pid = f'{base}-{i}'; i += 1
        used.add(pid)
        o = {'id': pid, 'n': it['name'], 'k': it['k'], 'la': it['la'], 'lo': it['lo'], 'e': it['e'], 'st': st, 'tz': tz}
        if it['k'] == 's':
            o['tri'] = it['tri']
        out.append(o)
    json.dump({'built': time.strftime('%Y-%m-%d'), 'places': out}, open(J('places.json'), 'w'), separators=(',', ':'), ensure_ascii=False)
    from collections import Counter
    print(Counter(p['k'] for p in out), file=sys.stderr)


if __name__ == '__main__':
    {'fetch': fetch, 'build': build}[sys.argv[1]]()
