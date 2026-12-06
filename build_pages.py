#!/usr/bin/env python3
"""Generate one static, crawlable page per ski area (plus sitemap.xml and robots.txt) from forecast.json."""
import html, json, os, re
from datetime import date

HERE = os.path.dirname(os.path.abspath(__file__))
SITE = os.environ.get('SITE_URL', 'https://powpatrol.pages.dev').rstrip('/')
OUT = os.environ.get('OUT_DIR', os.path.join(HERE, 'site'))
AREA = {'wasatch': 'Utah', 'north': 'Wyoming / Montana', 'colorado': 'Colorado', 'tahoe': 'California / Nevada'}
slug = lambda n: re.sub(r'[^a-z0-9]+', '-', n.lower()).strip('-')
esc = html.escape


def wk(d):
    return date.fromisoformat(d).strftime('%a %b %-d')


def row(d):
    v = lambda x: '' if x is None else '%.1f' % x
    if d['s'] is None:
        return '<tr><td>%s</td><td>–</td><td></td><td></td></tr>' % wk(d['d'])
    return '<tr><td>%s</td><td class="s">%.1f"</td><td>%s</td><td>%s</td></tr>' % (wk(d['d']), d['s'], v(d['nbm']), v(d['gfs']))


def main():
    fc = json.load(open(os.path.join(HERE, 'forecast.json')))
    src = json.load(open(os.path.join(HERE, 'points_src.json')))
    os.makedirs(os.path.join(OUT, 'snow'), exist_ok=True)
    resorts = []
    for key, reg in src['regions'].items():
        for r in reg['resorts']:
            p = fc['places'].get(f'{key}|{r["name"]}')
            if p:
                resorts.append((key, r, p))
    names = {}
    for key, r, _ in resorts:
        names.setdefault(slug(r['name']), []).append(r['name'])
    dup = [s for s, v in names.items() if len(v) > 1]
    if dup:
        raise SystemExit('duplicate slugs: ' + ', '.join(dup))
    upd = fc['updated'].replace('T', ' ')
    head_css = ('body{font:16px/1.55 system-ui,-apple-system,sans-serif;margin:0;color:#14213a;background:#f1f5fb}'
                'main{max-width:760px;margin:0 auto;padding:20px 16px}a{color:#2f6df6}h1{letter-spacing:-.5px;margin:.2em 0}'
                'table{border-collapse:collapse;width:100%;font-size:15px}th,td{padding:6px 8px;border-bottom:1px solid #e1e8f3;text-align:right}'
                'th:first-child,td:first-child{text-align:left}.s{font-weight:700}.mut{color:#5d6b85;font-size:13px}'
                '.near a{display:inline-block;margin:0 10px 6px 0}'
                '@media(prefers-color-scheme:dark){body{background:#0c1426;color:#e9eefb}th,td{border-color:#233253}a{color:#6d9bff}.mut{color:#93a3c2}}')
    urls = [SITE + '/']
    for key, r, p in resorts:
        days = p['days'][15:]
        tot = lambda a, b: round(sum(d['s'] or 0 for d in days[a:b]))
        n5, n10, n15 = tot(0, 5), tot(0, 10), tot(0, 15)
        peak = max(days[:15], key=lambda d: d['s'] or 0)
        s = slug(r['name'])
        name, area = r['name'], AREA[key]
        title = f'{name} Snow Forecast: 15-Day Snowfall | Pow Patrol'
        desc = (f'Free 15-day snow forecast for {name}, {area}: about {n5}" in the next 5 days and {n15}" over 15 days. '
                f'Updated several times a day from NOAA models.')
        rows = ''.join(row(d) for d in days)
        near = ''.join(f'<a href="{slug(o["name"])}.html">{esc(o["name"])}</a>' for k2, o, _ in resorts if k2 == key and o['name'] != name)
        ld = json.dumps({'@context': 'https://schema.org', '@type': 'WebPage', 'name': title, 'description': desc,
                         'dateModified': fc['updated'], 'url': f'{SITE}/snow/{s}.html'})
        page = f'''<!doctype html>
<html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>{esc(title)}</title><meta name="description" content="{esc(desc)}">
<link rel="canonical" href="{SITE}/snow/{s}.html"><link rel="icon" href="../logo.svg">
<meta property="og:title" content="{esc(title)}"><meta property="og:description" content="{esc(desc)}"><meta property="og:type" content="website">
<meta property="og:url" content="{SITE}/snow/{s}.html"><meta property="og:image" content="{SITE}/og-image.png"><meta name="twitter:card" content="summary_large_image">
<script type="application/ld+json">{ld}</script>
<style>{head_css}</style>
<main><p><a href="../">← Pow Patrol</a> · <a href="../?region={key}">{esc(area)} forecasts</a></p>
<h1>{esc(name)} snow forecast</h1>
<p>{esc(name)} ({round(r["elev"]*3.28084):,} ft forecast point, {esc(area)}) is forecast to get about <b>{n5}"</b> of snow in the next 5 days,
<b>{n10}"</b> over 10 days and <b>{n15}"</b> over 15 days. The biggest day is {wk(peak["d"])} at {peak["s"]:.1f}".</p>
<table><tr><th>Day</th><th>Blend</th><th>NBM</th><th>GFS</th></tr>{rows}</table>
<p class="mut">Inches of snow per day, converted from model liquid precipitation with a temperature-based snow ratio. Updated {upd} UTC.
Days beyond about 7 are low-skill: use them for trends, not totals. The forecast point is a smoothed model grid cell, so conditions at the lifts can differ.
Not an avalanche forecast.</p>
<p class="near">Nearby: {near}</p>
<p class="mut"><a href="../about.html">About and data sources</a> · <a href="../privacy.html">Privacy</a> · <a href="../terms.html">Terms</a></p></main>'''
        open(os.path.join(OUT, 'snow', s + '.html'), 'w').write(page)
        urls.append(f'{SITE}/snow/{s}.html')
    urls += [f'{SITE}/about.html']
    today = fc['updated'][:10]
    open(os.path.join(OUT, 'sitemap.xml'), 'w').write(
        '<?xml version="1.0" encoding="UTF-8"?><urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">'
        + ''.join(f'<url><loc>{u}</loc><lastmod>{today}</lastmod></url>' for u in urls) + '</urlset>')
    open(os.path.join(OUT, 'robots.txt'), 'w').write(f'User-agent: *\nAllow: /\nSitemap: {SITE}/sitemap.xml\n')
    # Crawlable resort list for the home page (it is otherwise filled in by JavaScript)
    links = ''.join(f'<a href="snow/{slug(r["name"])}.html">{esc(r["name"])}</a> ' for _, r, _ in resorts)
    idx = open(os.path.join(HERE, 'index.html')).read()
    idx = idx.replace('<!--RESORT_LINKS-->', f'<nav class="all" aria-label="All ski areas"><b>All ski areas:</b> {links}</nav>')
    idx = idx.replace('https://powpatrol.pages.dev', SITE)
    open(os.path.join(OUT, 'index.html'), 'w').write(idx)
    print('pages:', len(resorts))


if __name__ == '__main__':
    main()
