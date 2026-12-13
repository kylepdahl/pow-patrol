import os
"""Draws og-image.png (1200x630) for link previews."""
from PIL import Image, ImageDraw, ImageFont
S = 2
W, H = 1200 * S, 630 * S
img = Image.new('RGB', (W, H))
px = img.load()
a, b = (15, 43, 91), (42, 163, 201)
for y in range(H):
    for x in range(W):
        t = (x / W * .6 + y / H * .4)
        px[x, y] = tuple(int(a[i] + (b[i] - a[i]) * t) for i in range(3))
d = ImageDraw.Draw(img, 'RGBA')
MAC = '/System/Library/Fonts/HelveticaNeue.ttc'
INTER = '/usr/share/fonts/opentype/inter/Inter-%s.otf'   # Linux fallback (Inter, SIL OFL)
font = lambda sz, bold=True: (ImageFont.truetype(MAC, sz * S, index=1 if bold else 0) if os.path.exists(MAC)
                              else ImageFont.truetype(INTER % ('Bold' if bold else 'Regular'), sz * S))

# mountain mascot (same drawing as logo.svg), scaled into the right half
k, ox, oy = 2.3 * S, 790 * S, 45 * S
P = lambda pts: [(ox + x * k, oy + y * k) for x, y in pts]
d.polygon(P([(12, 152), (90, 36), (168, 152)]), fill=(59, 151, 221, 255))
d.polygon(P([(90, 36), (61, 79), (74, 75), (82, 86), (92, 75), (103, 86), (110, 75), (119, 79)]), fill='white')
for cx in (72, 108):
    d.ellipse([ox + (cx - 7) * k, oy + 105 * k, ox + (cx + 7) * k, oy + 119 * k], fill=(11, 28, 48))
d.arc([ox + 70 * k, oy + 106 * k, ox + 110 * k, oy + 150 * k], 20, 160, fill=(11, 28, 48), width=int(6 * k))
for cx in (58, 122):
    d.ellipse([ox + (cx - 6) * k, oy + 121 * k, ox + (cx + 6) * k, oy + 133 * k], fill=(255, 143, 163))
for fx, fy, r in [(32, 46, 20), (150, 58, 14), (22, 100, 9), (160, 110, 10)]:
    for ang in (0, 60, 120):
        import math
        dx, dy = math.cos(math.radians(ang)) * r, math.sin(math.radians(ang)) * r
        d.line([ox + (fx - dx) * k, oy + (fy - dy) * k, ox + (fx + dx) * k, oy + (fy + dy) * k], fill='white', width=int(3 * k))

d.text((70 * S, 110 * S), 'Whiteroom', font=font(112), fill='white')
d.text((74 * S, 280 * S), 'Free 15-day snow forecasts', font=font(46, False), fill=(255, 255, 255, 235))
d.text((74 * S, 340 * S), 'Ski areas across the US and Canada', font=font(34, False), fill=(255, 255, 255, 190))

# heat-strip row, like the site
cols = [(237, 241, 248), (207, 227, 255), (143, 211, 244), (106, 168, 255), (141, 107, 255), (217, 70, 239)]
vals = [0, 1, 2, 4, 6, 9, 12, 7, 3, 1, 0, 2, 5, 8]
lvl = lambda v: 0 if v < 1 else 1 if v < 4 else 2 if v < 8 else 3 if v < 12 else 4 if v < 18 else 5
x0, y0, cw, gap = 74, 480, 66, 8
for i, v in enumerate(vals):
    x = (x0 + i * (cw + gap)) * S
    d.rounded_rectangle([x, y0 * S, x + cw * S, (y0 + 78) * S], radius=12 * S, fill=cols[lvl(v)] + (255,))
    d.text((x + cw * S / 2, (y0 + 28) * S), str(v), font=font(34), fill=(20, 33, 58) if lvl(v) < 3 else 'white', anchor='mm')
img.resize((1200, 630), Image.LANCZOS).save('og-image.png', optimize=True)
