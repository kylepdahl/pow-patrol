"""Shaded-relief map tiles for map.html: tiles/hs/{z}/{x}/{y}.webp, zoom 3-7, web-mercator, transparent
(black shadows, white highlights) so one set works on the light and the dark map. Run by hand; output is committed.

Elevation: AWS Terrain Tiles (Tilezen, Terrarium encoding), open data on AWS, no key. Required credit, shown on the
map page: USGS 3DEP, SRTM and GMTED2010 courtesy of the U.S. Geological Survey; ETOPO1 from the U.S. National Oceanic
and Atmospheric Administration; Canada's CDEM, which contains information licensed under the Open Government
Licence - Canada; and INEGI, Continental relief, 2016 (Mexico).

    python3 tools/make_hillshade_tiles.py
    python3 tools/make_hillshade_tiles.py 8 -125 31 -103 50     # extra detail tiles at one zoom for a box -> tiles/hs8

The second form writes only that zoom, for sharper terrain when zoomed in on the mountains; map.js lays those tiles over
the regional ones inside the box. Its shading is a little gentler (less vertical exaggeration) because finer tiles show
steeper slopes.
"""
import io, math, os, sys
from concurrent.futures import ThreadPoolExecutor

import numpy as np
import requests
from PIL import Image
from scipy.ndimage import gaussian_filter

Z = 7
X0, X1, Y0, Y1 = 18, 41, 41, 54          # z7 tiles covering about 129W-64W, 23N-53N (lower 48 and southern Canada)
EXAG, OUT, ONLY = 2.2, 'hs', False
if len(sys.argv) == 6:                   # detail mode: one zoom, one box
    Z = int(sys.argv[1])
    w_, s_, e_, n_ = map(float, sys.argv[2:])
    tx = lambda lo: int((lo + 180) / 360 * 2 ** Z)
    ty = lambda la: int((1 - math.asinh(math.tan(math.radians(la))) / math.pi) / 2 * 2 ** Z)
    X0, X1, Y0, Y1 = tx(w_), tx(e_), ty(n_), ty(s_)
    EXAG, OUT, ONLY = 1.6, f'hs{Z}', True
CACHE = f'/tmp/terrarium{Z}'
UA = {'User-Agent': 'pow-patrol map tiles (one-off build)'}
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def fetch(tx, ty):
    p = os.path.join(CACHE, f'{tx}_{ty}.png')
    if not os.path.exists(p):
        for _ in range(4):
            try:
                r = requests.get(f'https://s3.amazonaws.com/elevation-tiles-prod/terrarium/{Z}/{tx}/{ty}.png', headers=UA, timeout=60)
                if r.status_code == 200:
                    open(p, 'wb').write(r.content)
                    break
            except requests.RequestException:
                pass
    a = np.asarray(Image.open(p).convert('RGB'), np.float32)
    return tx, ty, a[..., 0] * 256 + a[..., 1] + a[..., 2] / 256 - 32768


def main():
    os.makedirs(CACHE, exist_ok=True)
    nx, ny = X1 - X0 + 1, Y1 - Y0 + 1
    z = np.zeros((ny * 256, nx * 256), np.float32)
    with ThreadPoolExecutor(8) as ex:
        for tx, ty, a in ex.map(lambda t: fetch(*t), [(x, y) for x in range(X0, X1 + 1) for y in range(Y0, Y1 + 1)]):
            z[(ty - Y0) * 256:(ty - Y0 + 1) * 256, (tx - X0) * 256:(tx - X0 + 1) * 256] = a
    z = gaussian_filter(np.maximum(z, 0), 0.8)
    # metres per pixel shrink with latitude in web mercator
    rows = np.arange(ny * 256) + Y0 * 256 + .5
    lat = np.degrees(np.arctan(np.sinh(math.pi * (1 - 2 * rows / (256 * 2 ** Z)))))
    mpp = (156543.034 / 2 ** Z) * np.cos(np.radians(lat))[:, None]
    gy, gx = np.gradient(z * EXAG)           # vertical exaggeration (2.2x) so ranges read at regional zooms
    gx, gy = gx / mpp, gy / mpp
    dzde, dzdn = gx, -gy
    az, alt = math.radians(315), math.radians(42)
    le, ln, lu = math.sin(az) * math.cos(alt), math.cos(az) * math.cos(alt), math.sin(alt)
    hs = (-dzde * le - dzdn * ln + lu) / np.sqrt(dzde ** 2 + dzdn ** 2 + 1)
    rel = hs / lu                                         # 1 = flat
    shade = np.clip((1 - rel) * 1.15, 0, .78)            # shadow strength (alpha of black)
    light = np.clip((rel - 1) * 1.6, 0, .35)             # highlight strength (alpha of white)
    out = os.path.join(ROOT, 'tiles', OUT)
    n = size = 0
    for zz in ([Z] if ONLY else range(Z, 2, -1)):
        f = 2 ** (Z - zz)
        if f > 1:   # average down to this zoom
            h, w = shade.shape[0] // f * f, shade.shape[1] // f * f
            sh = shade[:h, :w].reshape(h // f, f, w // f, f).mean((1, 3))
            li = light[:h, :w].reshape(h // f, f, w // f, f).mean((1, 3))
        else:
            sh, li = shade, light
        ox, oy = X0 * 256 // f, Y0 * 256 // f        # pixel offset of the mosaic at this zoom
        for ty in range(oy // 256, (oy + sh.shape[0] - 1) // 256 + 1):
            for tx in range(ox // 256, (ox + sh.shape[1] - 1) // 256 + 1):
                tile = np.zeros((256, 256, 4), np.float32)
                r0, c0 = ty * 256 - oy, tx * 256 - ox
                rs, cs = max(r0, 0), max(c0, 0)
                re, ce = min(r0 + 256, sh.shape[0]), min(c0 + 256, sh.shape[1])
                if rs < re and cs < ce:
                    s, l = sh[rs:re, cs:ce], li[rs:re, cs:ce]
                    a = np.maximum(s, l)
                    v = np.where(s >= l, 0, 255)
                    tile[rs - r0:re - r0, cs - c0:ce - c0, 0:3] = v[..., None]
                    tile[rs - r0:re - r0, cs - c0:ce - c0, 3] = a * 255
                d = os.path.join(out, str(zz), str(tx))
                os.makedirs(d, exist_ok=True)
                p = os.path.join(d, f'{ty}.webp')
                Image.fromarray(tile.clip(0, 255).astype(np.uint8), 'RGBA').save(p, 'WEBP', quality=70, method=6)
                n += 1
                size += os.path.getsize(p)
    w0 = X0 / 2 ** Z * 360 - 180
    w1 = (X1 + 1) / 2 ** Z * 360 - 180
    la = lambda y: math.degrees(math.atan(math.sinh(math.pi * (1 - 2 * y / 2 ** Z))))
    print(f'{n} tiles, {size // 1024} KB; bounds [{w0:.3f}, {la(Y1 + 1):.3f}, {w1:.3f}, {la(Y0):.3f}]')


if __name__ == '__main__':
    sys.exit(main())
