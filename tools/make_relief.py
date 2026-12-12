#!/usr/bin/env python3
"""Rebuild relief.webp and relief-dark.webp: shaded terrain under the snow map, in the snow map's pixel space (NBM CONUS grid / F).

Elevation: AWS Terrain Tiles, Terrarium format (open data on AWS, built by Tilezen/joerd from public-domain USGS 3DEP,
SRTM, GMTED2010 and NOAA ETOPO1, plus Natural Resources Canada CDEM under the Open Government Licence - Canada and
INEGI continental relief for Mexico). Keep the credit line on the map page that names them.
Usage: python3 tools/make_relief.py     (downloads ~150 tiles once into /tmp/terrarium; output is committed)"""
import math, os, sys
from io import BytesIO
import numpy as np
import requests
from PIL import Image

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from make_map_lines import R, LOV, D, NI, NJ, N, K, X0, Y0   # same projection as the outlines

Z, F = 6, 1                     # tile zoom; relief pixel = F grid cells (2.5 km)
CACHE = '/tmp/terrarium'
UA = {'User-Agent': 'PowPatrol/1.0 (snow forecast site)'}


def latlon(col, row):
    """Inverse of make_map_lines.xy for grid (col, row), row counted from the south edge."""
    x, y = X0 + col * D, Y0 + row * D
    rho = np.hypot(x, y)
    th = np.arctan2(x, -y)
    lon = LOV + np.degrees(th / N)
    lat = np.degrees(2 * np.arctan((R * K / rho) ** (1 / N)) - np.pi / 2)
    return lat, (lon + 180) % 360 - 180


def tile(tx, ty):
    os.makedirs(CACHE, exist_ok=True)
    p = os.path.join(CACHE, f'{Z}_{tx}_{ty}.png')
    if not os.path.exists(p):
        r = requests.get(f'https://s3.amazonaws.com/elevation-tiles-prod/terrarium/{Z}/{tx}/{ty}.png', headers=UA, timeout=60)
        r.raise_for_status()
        open(p, 'wb').write(r.content)
    a = np.asarray(Image.open(p).convert('RGB'), dtype=np.float32)
    return a[..., 0] * 256 + a[..., 1] + a[..., 2] / 256 - 32768


def main():
    w, h = NI // F, NJ // F
    cols = (np.arange(w) + .5) * F
    rows = (NJ - 1) - (np.arange(h) + .5) * F            # image row 0 = north
    C, Rw = np.meshgrid(cols, rows)
    lat, lon = latlon(C, Rw)
    n = 2 ** Z
    X = (lon + 180) / 360 * n
    Y = (1 - np.arcsinh(np.tan(np.radians(lat))) / np.pi) / 2 * n
    z = np.zeros((h, w), np.float32)
    tiles = {}
    for tx, ty in sorted(set(zip(X.astype(int).ravel(), Y.astype(int).ravel()))):
        tiles[(tx, ty)] = tile(tx, ty)
    print('tiles', len(tiles))
    TX, TY = X.astype(int), Y.astype(int)
    px, py = ((X - TX) * 256).astype(int).clip(0, 255), ((Y - TY) * 256).astype(int).clip(0, 255)
    for (tx, ty), a in tiles.items():
        m = (TX == tx) & (TY == ty)
        z[m] = a[py[m], px[m]]
    # hillshade, light from the northwest, 45 degrees up; terrain exaggerated 3x so ranges read at this scale
    from scipy.ndimage import gaussian_filter
    land = z > 0
    zs = gaussian_filter(np.where(land, z, 0), 1.0)         # soften the nearest-pixel sampling
    cell = D * F
    gy, gx = np.gradient(zs * 8, cell)   # 8x vertical exaggeration: at 2.5 km cells real slopes are too gentle to shade
    dzde, dzdn = gx, -gy                                   # image rows run south, so north is minus
    nrm = np.sqrt(dzde ** 2 + dzdn ** 2 + 1)
    az, alt = math.radians(315), math.radians(45)          # light from the northwest, 45 degrees up
    le, ln, lu = math.sin(az) * math.cos(alt), math.cos(az) * math.cos(alt), math.sin(alt)
    hs = (-dzde * le - dzdn * ln + lu) / nrm
    print('hs percentiles', np.percentile(hs[land], [1, 10, 50, 90, 99]).round(3))
    flat = math.sin(alt)
    m = np.clip(hs / flat, 0, 1.25)[..., None]               # 1 = flat ground, under 1 = shaded slope, over 1 = lit slope
    hi = np.clip((zs - 800) / 2400, 0, 1)[..., None]         # 0 at 800 m and below, 1 at 3200 m and up
    root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    # two opaque versions, so the page can match the visitor's light or dark setting
    for name, sea, low, high, k in (('relief.webp', (206, 220, 238), (240, 242, 245), (214, 219, 228), .72),
                                    ('relief-dark.webp', (9, 16, 31), (30, 43, 70), (48, 62, 92), .65)):
        base = np.array(low, np.float32) * (1 - hi) + np.array(high, np.float32) * hi
        shade = 1 - k * (1 - np.minimum(m, 1))                 # darken shaded slopes
        lit = 1 + .35 * np.maximum(m - 1, 0) / .25             # brighten lit slopes a little
        rgb = np.where(m < 1, base * shade, base + (255 - base) * (lit - 1) * .5)
        rgb[~land] = sea
        out = os.path.join(root, name)
        Image.fromarray(rgb.clip(0, 255).astype(np.uint8), 'RGB').save(out, 'WEBP', quality=72, method=6)
        print(name, w, 'x', h, os.path.getsize(out) // 1024, 'KB')


if __name__ == '__main__':
    main()
