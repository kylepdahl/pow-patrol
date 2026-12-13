"""Shared site chrome for every page: the top app bar and the phone tab bar.

Whiteroom's own look (Dec 2026 overhaul): a dark "night ink" bar, an "alpenglow" orange for
actions and the active tab, our existing snow-amount colour scale for numbers. All icons are
drawn here by hand (no icon fonts or third-party files).
"""

ICONS = {
    'home': '<path d="M4 11.5 12 5l8 6.5V20a1 1 0 0 1-1 1h-4.5v-6h-5v6H5a1 1 0 0 1-1-1z"/>',
    'map': '<path d="M3 6.5 9 4l6 2.5L21 4v13.5L15 20l-6-2.5L3 20z"/><path d="M9 4v13.5M15 6.5V20"/>',
    'best': '<path d="M4 20V13h4v7M10 20V8h4v12M16 20v-9h4v9M3 20h18"/>',
    'search': '<circle cx="10.5" cy="10.5" r="6"/><path d="m15 15 5 5"/>',
    'info': '<circle cx="12" cy="12" r="8.5"/><path d="M12 11v6M12 7.5v.5"/>',
}


def icon(k, size=22):
    return (f'<svg width="{size}" height="{size}" viewBox="0 0 24 24" fill="none" stroke="currentColor" '
            f'stroke-width="1.9" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">{ICONS[k]}</svg>')


def appbar(up, active=''):
    cur = lambda k: ' aria-current="page"' if k == active else ''
    return (f'<header class="ab"><div class="abw"><a class="abl" href="{up}"><img src="{up}logo.svg" width="30" height="30" alt=""><span class="wm"><b>white</b>room</span></a>'
            f'<nav class="abn" aria-label="Main"><a href="{up}"{cur("home")}>Forecasts</a><a href="{up}map.html"{cur("map")}>Snow map</a>'
            f'<a href="{up}#board"{cur("best")}>Best snow</a><a href="{up}about.html"{cur("about")}>About</a></nav>'
            f'<a class="abs" href="{up}#q" aria-label="Search ski areas">{icon("search", 20)}</a></div></header>')


def tabbar(up, active=''):
    cur = lambda k: ' aria-current="page"' if k == active else ''
    tabs = [('home', up, 'Home'), ('map', up + 'map.html', 'Map'), ('best', up + '#board', 'Best snow'), ('search', up + '#q', 'Search')]
    return '<nav class="tb" aria-label="Main">' + ''.join(f'<a href="{h}"{cur(k)}>{icon(k)}<span>{t}</span></a>' for k, h, t in tabs) + '</nav>'


def fill(html, up, active=''):
    """Replace the <!--APPBAR--> and <!--TABBAR--> markers in a hand-written page."""
    return html.replace('<!--APPBAR-->', appbar(up, active)).replace('<!--TABBAR-->', tabbar(up, active))
