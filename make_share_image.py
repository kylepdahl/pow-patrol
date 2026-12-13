"""Draws og-image.png (1200x630) for link previews: the Whiteroom mark, wordmark and a 15-day bar graph."""
import math
import os
from PIL import Image, ImageDraw, ImageFont

S = 2
W, H = 1200 * S, 630 * S
INK, FLAKE = (10, 10, 10), (91, 140, 255)
img = Image.new('RGB', (W, H), INK)
d = ImageDraw.Draw(img, 'RGBA')
MAC = '/System/Library/Fonts/HelveticaNeue.ttc'
INTER = '/usr/share/fonts/opentype/inter/Inter-%s.otf'   # Linux fallback (Inter, SIL OFL)
font = lambda sz, bold=True: (ImageFont.truetype(MAC, sz * S, index=1 if bold else 0) if os.path.exists(MAC)
                              else ImageFont.truetype(INTER % ('Bold' if bold else 'Regular'), sz * S))


def line(x0, y0, x1, y1, w, col):
    d.line([x0, y0, x1, y1], fill=col, width=w)
    for x, y in ((x0, y0), (x1, y1)):   # round caps
        d.ellipse([x - w / 2, y - w / 2, x + w / 2, y + w / 2], fill=col)


# the mark (same geometry as logo.svg): white brackets = the room, blue snowflake inside
ox, oy, k = 860 * S, 95 * S, 4.6 * S          # logo.svg is 64 units square
P = lambda x, y: (ox + x * k, oy + y * k)
bw = int(4.5 * k)
for xs, xe in ((14, 20), (50, 44)):          # left and right bracket: top arm, upright, bottom arm
    d.line([P(xe, 15), P(xs, 15), P(xs, 49), P(xe, 49)], fill='white', width=bw, joint='curve')
cx, cy, r, fw = 32, 32, 11.5, int(2.7 * k)
for j in range(6):
    a = math.radians(90 + 60 * j)
    line(*P(cx, cy), *P(cx + r * math.cos(a), cy - r * math.sin(a)), fw, FLAKE)
    bx, by, L = cx + r * .58 * math.cos(a), cy - r * .58 * math.sin(a), r * .27
    for s in (-1, 1):
        aa = a + s * math.radians(45)
        line(*P(bx, by), *P(bx + L * math.cos(aa), by - L * math.sin(aa)), fw, FLAKE)

# wordmark: "white" heavy, "room" regular
x = 70 * S
d.text((x, 110 * S), 'white', font=font(118), fill='white')
x += d.textlength('white', font=font(118))
d.text((x, 110 * S), 'room', font=font(118, False), fill='white')
d.text((74 * S, 280 * S), 'Free 15-day snow forecasts', font=font(46, False), fill=(255, 255, 255, 235))
d.text((74 * S, 340 * S), 'Ski areas across the US and Canada', font=font(34, False), fill=(255, 255, 255, 170))

# 15-day bar graph, like the site (days 8-15 faded as low skill)
cols = [(63, 63, 70), (140, 196, 255), (69, 160, 240), (47, 109, 246), (124, 92, 255), (217, 70, 239)]
vals = [1, 3, 6, 11, 7, 2, 0, 1, 4, 9, 14, 6, 2, 0, 1]
lvl = lambda v: 0 if v < 1 else 1 if v < 4 else 2 if v < 8 else 3 if v < 12 else 4 if v < 18 else 5
x0, base, cw, gap, hmax = 74, 590, 52, 12, 150
for i, v in enumerate(vals):
    bx = (x0 + i * (cw + gap)) * S
    h = max(6, hmax * v / max(vals))
    alpha = 255 if i < 7 else 130
    d.rounded_rectangle([bx, (base - h) * S, bx + cw * S, base * S], radius=8 * S, fill=cols[lvl(v)] + (alpha,))
    if v >= 1:
        d.text((bx + cw * S / 2, (base - h - 18) * S), str(v), font=font(24), fill=(255, 255, 255, alpha), anchor='mm')
img.resize((1200, 630), Image.LANCZOS).save('og-image.png', optimize=True)
