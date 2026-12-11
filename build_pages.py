#!/usr/bin/env python3
"""Generate crawlable static pages (one per ski area, one per state/province), sitemap.xml and robots.txt."""
import html, json, os
from datetime import date

HERE = os.path.dirname(os.path.abspath(__file__))
SITE = os.environ.get('SITE_URL', 'https://powpatrol.pages.dev').rstrip('/')
OUT = os.environ.get('OUT_DIR', os.path.join(HERE, 'site'))
NAMES = {'AL': 'Alabama', 'AK': 'Alaska', 'AZ': 'Arizona', 'AR': 'Arkansas', 'CA': 'California', 'CO': 'Colorado', 'CT': 'Connecticut',
 'GA': 'Georgia', 'ID': 'Idaho', 'IL': 'Illinois', 'IN': 'Indiana', 'IA': 'Iowa', 'KY': 'Kentucky', 'ME': 'Maine', 'MD': 'Maryland',
 'MA': 'Massachusetts', 'MI': 'Michigan', 'MN': 'Minnesota', 'MO': 'Missouri', 'MT': 'Montana', 'NV': 'Nevada', 'NH': 'New Hampshire',
 'NJ': 'New Jersey', 'NM': 'New Mexico', 'NY': 'New York', 'NC': 'North Carolina', 'OH': 'Ohio', 'OR': 'Oregon', 'PA': 'Pennsylvania',
 'RI': 'Rhode Island', 'SD': 'South Dakota', 'TN': 'Tennessee', 'UT': 'Utah', 'VT': 'Vermont', 'VA': 'Virginia', 'WA': 'Washington',
 'WV': 'West Virginia', 'ND': 'North Dakota', 'NE': 'Nebraska', 'KS': 'Kansas', 'OK': 'Oklahoma', 'NT': 'Northwest Territories', 'YT': 'Yukon', 'PE': 'Prince Edward Island', 'DE': 'Delaware', 'FL': 'Florida', 'HI': 'Hawaii', 'LA': 'Louisiana', 'MS': 'Mississippi', 'SC': 'South Carolina', 'TX': 'Texas', 'WI': 'Wisconsin', 'WY': 'Wyoming', 'AB': 'Alberta', 'BC': 'British Columbia', 'MB': 'Manitoba',
 'NB': 'New Brunswick', 'NL': 'Newfoundland and Labrador', 'NS': 'Nova Scotia', 'ON': 'Ontario', 'QC': 'Quebec', 'SK': 'Saskatchewan'}
esc = html.escape
CSS = ('body{font:16px/1.55 system-ui,-apple-system,sans-serif;margin:0;color:#14213a;background:#f1f5fb}'
       'main{max-width:760px;margin:0 auto;padding:20px 16px}a{color:#2f6df6}h1{letter-spacing:-.5px;margin:.2em 0}'
       'table{border-collapse:collapse;width:100%;font-size:15px}th,td{padding:6px 8px;border-bottom:1px solid #e1e8f3;text-align:right}'
       'th:first-child,td:first-child{text-align:left;white-space:nowrap}.tw{overflow-x:auto}td{white-space:nowrap}'
       '@media(max-width:480px){table{font-size:13px}th,td{padding:5px 4px}}'
       '.s{font-weight:700}.mut{color:#5d6b85;font-size:13px}.near a{display:inline-block;margin:0 10px 6px 0}'
       '.btn{display:inline-block;background:#2f6df6;color:#fff;border-radius:999px;padding:8px 16px;text-decoration:none;font-weight:600}'
       '@media(prefers-color-scheme:dark){body{background:#0c1426;color:#e9eefb}th,td{border-color:#233253}a{color:#6d9bff}.mut{color:#93a3c2}}')


def wk(d):
    return date.fromisoformat(d).strftime('%a %b %-d')


def shell(title, desc, path, body, depth=1):
    up = '../' * depth
    return f'''<!doctype html>
<html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>{esc(title)}</title><meta name="description" content="{esc(desc)}">
<link rel="canonical" href="{SITE}/{path}"><link rel="icon" href="{up}logo.svg">
<meta property="og:title" content="{esc(title)}"><meta property="og:description" content="{esc(desc)}"><meta property="og:type" content="website">
<meta property="og:url" content="{SITE}/{path}"><meta property="og:image" content="{SITE}/og-image.png"><meta name="twitter:card" content="summary_large_image">
<style>{CSS}</style>
<main><p><a href="{up}">← Pow Patrol</a></p>{body}
<p class="mut"><a href="{up}about.html">About and data sources</a> · <a href="{up}privacy.html">Privacy</a> · <a href="{up}terms.html">Terms</a> · Ski area locations © <a href="https://www.openstreetmap.org/copyright">OpenStreetMap contributors</a></p></main>'''


def main():
    fc = json.load(open(os.path.join(HERE, 'forecast.json')))
    places = json.load(open(os.path.join(HERE, 'places.json')))['places']
    dates = fc['dates']
    ti = 15
    wpath = os.path.join(HERE, 'weather.json')
    wx = json.load(open(wpath)) if os.path.exists(wpath) else None   # daily weather; pages still build without it
    os.makedirs(os.path.join(OUT, 'snow'), exist_ok=True)
    os.makedirs(os.path.join(OUT, 'state'), exist_ok=True)
    upd = fc['updated'].replace('T', ' ')
    resorts = []
    for p in places:
        if p['k'] != 'r' or p['id'] not in fc['p']:
            continue
        v = [None if x is None else x / 10 for x in fc['p'][p['id']]]
        resorts.append((p, v))
    sm = lambda a: sum(x or 0 for x in a)
    urls = [SITE + '/', SITE + '/about.html']
    by_state = {}
    for p, v in resorts:
        by_state.setdefault(p['st'], []).append((p, v))
        days = v[ti:ti + 15]
        n5, n10, n15 = round(sm(days[:5])), round(sm(days[:10])), round(sm(days))
        k = max(range(15), key=lambda i: days[i] or 0)
        st = NAMES.get(p['st'], p['st'])
        title = f'{p["n"]} Snow Forecast: 15-Day Snowfall | Pow Patrol'
        desc = f'Free 15-day snow forecast for {p["n"]}, {st}: about {n5}" in the next 5 days and {n15}" over 15 days. Updated several times a day from NOAA models.'
        rows = ''.join(day_row(dates[ti + i], days[i], wx_day(wx, p['id'], dates[ti + i])) for i in range(15) if ti + i < len(dates))
        near = sorted([(q, w) for q, w in by_state_all(resorts, p['st']) if q['id'] != p['id']], key=lambda t: (t[0]['la'] - p['la']) ** 2 + (t[0]['lo'] - p['lo']) ** 2)[:8]
        nl = ''.join(f'<a href="{q["id"]}.html">{esc(q["n"])}</a>' for q, _ in near)
        elev = f'{p["e"]:,} ft ' if p['e'] else ''
        body = f'''<h1>{esc(p["n"])} snow forecast</h1>
<p>{esc(p["n"])} ({elev}forecast point, {esc(st)}) is forecast to get about <b>{n5}"</b> of snow in the next 5 days, <b>{n10}"</b> over 10 days and <b>{n15}"</b> over 15 days. The biggest day is {wk(dates[ti + k])} at {days[k] or 0:.1f}".</p>
<p><a class="btn" href="../?add={p["id"]}">+ Add to my places</a></p>
<div class="tw"><table><tr><th>Day</th><th>Snow</th><th>Ratio</th><th>High / low</th><th>Wind</th><th>Snow level</th></tr>{rows}</table></div>
<p class="mut">Snow is inches per day, converted from model liquid precipitation with a temperature-based snow ratio. Ratio is inches of snow per inch of water (higher is lighter, drier snow).
Temperatures are °F at the forecast point's elevation, from 6-hourly model values, so highs and lows are approximate. Wind is the strongest 10 m wind in mph, with gusts in brackets.
Snow level is the height where rain turns to snow while it's precipitating. Ratio, gusts and snow level come from the National Blend of Models and run about 10 days out. Updated {upd} UTC.
Days beyond about 7 are low-skill: use them for trends, not totals. The forecast point is a smoothed model grid cell, so conditions at the lifts can differ. Not an avalanche forecast.</p>
<p class="near">More in <a href="../state/{p["st"].lower()}.html">{esc(st)}</a>: {nl}</p>'''
        open(os.path.join(OUT, 'snow', p['id'] + '.html'), 'w').write(shell(title, desc, f'snow/{p["id"]}.html', body))
        urls.append(f'{SITE}/snow/{p["id"]}.html')
    for st, lst in by_state.items():
        name = NAMES.get(st, st)
        lst.sort(key=lambda t: -sm(t[1][ti:ti + 5]))
        rows = ''.join('<tr><td><a href="../snow/%s.html">%s</a></td><td class="s">%d"</td><td>%d"</td></tr>' % (
            p['id'], esc(p['n']), round(sm(v[ti:ti + 5])), round(sm(v[ti:ti + 15]))) for p, v in lst)
        title = f'{name} Ski Area Snow Forecasts: 15-Day Snowfall | Pow Patrol'
        desc = f'Free 15-day snowfall forecasts for {len(lst)} ski areas in {name}, ranked by the most snow in the next 5 days.'
        body = f'<h1>{esc(name)} snow forecasts</h1><p>Ski areas in {esc(name)} ranked by forecast snowfall over the next 5 days.</p><table><tr><th>Ski area</th><th>Next 5 days</th><th>Next 15 days</th></tr>{rows}</table><p class="mut">Updated {upd} UTC. Automated estimates, not for avalanche or safety decisions.</p>'
        open(os.path.join(OUT, 'state', st.lower() + '.html'), 'w').write(shell(title, desc, f'state/{st.lower()}.html', body))
        urls.append(f'{SITE}/state/{st.lower()}.html')
    day = fc['updated'][:10]
    open(os.path.join(OUT, 'sitemap.xml'), 'w').write(
        '<?xml version="1.0" encoding="UTF-8"?><urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">'
        + ''.join(f'<url><loc>{u}</loc><lastmod>{day}</lastmod></url>' for u in urls) + '</urlset>')
    open(os.path.join(OUT, 'robots.txt'), 'w').write(f'User-agent: *\nAllow: /\nSitemap: {SITE}/sitemap.xml\n')
    links = ' '.join(f'<a href="state/{st.lower()}.html">{esc(NAMES.get(st, st))}</a>' for st in sorted(by_state, key=lambda s: NAMES.get(s, s)))
    idx = open(os.path.join(HERE, 'index.html')).read()
    idx = idx.replace('<!--RESORT_LINKS-->', f'<nav class="all" aria-label="Ski areas by state"><b>Ski areas by state or province:</b> {links}</nav>')
    idx = idx.replace('https://powpatrol.pages.dev', SITE)
    open(os.path.join(OUT, 'index.html'), 'w').write(idx)
    print('pages:', len(resorts), 'states:', len(by_state))


def wx_day(wx, pid, d):
    """(high, low, wind, gust, snow level in 100s of ft, ratio) for one place and day, or None."""
    if not wx or pid not in wx['p'] or d not in wx['dates']:
        return None
    k = wx['dates'].index(d)
    return [col[k] for col in wx['p'][pid]]


def day_row(d, snow, w):
    dash = '–'
    hi, lo, wind, gust, sl, r = w if w else [None] * 6
    temp = dash if hi is None or lo is None else f'{hi}° / {lo}°'
    wtxt = dash if wind is None else f'{wind}' + (f' ({gust})' if gust is not None else '')
    return ('<tr><td>%s</td><td class="s">%s</td><td>%s</td><td>%s</td><td>%s</td><td>%s</td></tr>' % (
        wk(d), dash if snow is None else '%.1f"' % snow, dash if r is None else f'{r}:1', temp, wtxt,
        dash if sl is None else f"{sl * 100:,} ft"))


def by_state_all(resorts, st):
    return [(p, v) for p, v in resorts if p['st'] == st]


if __name__ == '__main__':
    main()
