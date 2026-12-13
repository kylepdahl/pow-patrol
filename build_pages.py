#!/usr/bin/env python3
"""Generate crawlable static pages (one per ski area, one per state/province), sitemap.xml and robots.txt."""
import hashlib, html, json, math, os
from datetime import date, datetime, timedelta, timezone
from zoneinfo import ZoneInfo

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
CSS = (':root{--bg:#f6f6f7;--card:#fff;--ink:#0a0a0a;--mute:#5b5b66;--line:#e4e4e7;--brand:#2563eb;--h0:#f0f0f2;--h1:#cfe3ff;--h2:#8fd3f4;--h3:#6aa8ff;--h4:#8d6bff;--h5:#d946ef;--h0t:#71717a;--h1t:#27507f;--h2t:#0a4a66;--h3t:#fff;--h4t:#fff;--h5t:#fff}'
       '@media(prefers-color-scheme:dark){:root{--bg:#0a0a0a;--card:#161618;--ink:#f4f4f5;--mute:#a1a1aa;--line:#2a2a2e;--brand:#6d9bff;--h0:#1f1f23;--h1:#24467a;--h2:#1f7fa6;--h3:#3f77e0;--h4:#7a58f0;--h0t:#71717a;--h1t:#cfe3ff;--h2t:#e8fbff}}'
       '*{box-sizing:border-box}body{font:16px/1.5 system-ui,-apple-system,sans-serif;margin:0;color:var(--ink);background:var(--bg);font-variant-numeric:tabular-nums}'
       'a{color:var(--brand)}small{color:var(--mute)}'
       '.hero{background:linear-gradient(160deg,#0a0a0a,#18181b 60%,#27272a);color:#fff;padding:18px 0 22px}.hero a{color:#fff}'
       '.wrap{max-width:820px;margin:0 auto;padding:0 14px}.crumb{font-size:14px;opacity:.9;margin:0 0 10px}.crumb a{text-decoration:none}'
       'h1{letter-spacing:-.5px;margin:0;font-size:30px;line-height:1.15}.sub{opacity:.85;margin:4px 0 0;font-size:14px}'
       '.stats{display:grid;grid-template-columns:repeat(3,1fr);gap:10px;margin:16px 0 0}.stat{background:#ffffff1f;border-radius:14px;padding:10px 12px}'
       '.stat span{display:block;font-size:11px;text-transform:uppercase;letter-spacing:.6px;opacity:.85}.stat b{font-size:28px;line-height:1.1}'
       '.btn{display:inline-block;background:#fff;color:#1b4fb8!important;border-radius:999px;padding:8px 16px;text-decoration:none;font-weight:700;margin-top:14px}'
       '.card{background:var(--card);border:1px solid var(--line);border-radius:16px;padding:14px;margin:14px 0;box-shadow:0 1px 2px #0000000d}'
       '.card h2{margin:0 0 4px;font-size:18px}.lead{margin:0 0 4px;color:var(--mute);font-size:14px}'
       'table{border-collapse:collapse;width:100%;font-size:14px}th,td{padding:7px 6px;border-bottom:1px solid var(--line);text-align:right;white-space:nowrap}'
       'th:first-child,td:first-child{text-align:left}th{font-size:12px;color:var(--mute);font-weight:600}.tablewrap,.tw{overflow-x:auto}'
       '.chip{display:inline-block;min-width:46px;text-align:center;border-radius:8px;padding:2px 6px;font-weight:700;background:var(--h0);color:var(--h0t)}'
       '.h1{background:var(--h1);color:var(--h1t)}.h2{background:var(--h2);color:var(--h2t)}.h3{background:var(--h3);color:var(--h3t)}.h4{background:var(--h4);color:var(--h4t)}.h5{background:var(--h5);color:var(--h5t)}'
       'tr.today td{background:var(--h0)}details{margin-top:10px}summary{cursor:pointer;color:var(--brand);font-size:14px}'
       '.hc{overflow-x:auto;margin:6px 0}.hc svg{display:block}.gl{stroke:var(--line)}.ax{font:11px system-ui,sans-serif;fill:var(--mute)}.tt{fill:#d97706}'
       '.dy{font:600 12px system-ui,sans-serif;fill:var(--ink)}.dl{stroke:var(--mute);stroke-dasharray:2 3;opacity:.6}.frz{stroke:#d97706;stroke-dasharray:4 4;opacity:.6}'
       '.sb{fill:var(--h3)}.tl{fill:none;stroke:#f59e0b;stroke-width:2;stroke-linejoin:round}'
       '.hk{display:flex;gap:14px;flex-wrap:wrap;font-size:12px;color:var(--mute);margin:8px 0 0}.hk b{color:var(--ink)}'
       '.hk i{display:inline-block;width:12px;height:10px;border-radius:2px;margin-right:5px;vertical-align:-1px}.ks{background:var(--h3)}.kt{background:#f59e0b;height:3px!important;vertical-align:3px!important}'
       '.ht .dr th{text-align:left;background:var(--h0);font-size:12px;color:var(--ink)}.sv{font-weight:700}'
       '.rl{display:flex;flex-wrap:wrap;gap:8px;margin:10px 0 4px}.rl a{display:inline-flex;align-items:center;padding:9px 14px;border-radius:999px;border:1px solid var(--line);background:var(--card);color:inherit;text-decoration:none;font-weight:600;font-size:14px}.rl a:hover{border-color:#2563eb;color:#2563eb}.rl a span{opacity:.6;margin-left:4px}'
       '.rr{display:grid;grid-template-columns:1fr auto;gap:2px 10px;align-items:center;padding:8px 0;border-bottom:1px solid var(--line)}.rr:last-of-type{border-bottom:0}'
       '.rw{font-size:13px;color:var(--mute)}.rv{font-weight:700;text-align:right}.rv small{font-weight:400}'
       '.rg{grid-column:1/3;position:relative;height:12px;border-radius:6px;background:var(--h0)}.rg i{position:absolute;top:0;bottom:0;border-radius:6px;background:var(--h1)}'
       '.rg b{position:absolute;top:-3px;width:4px;height:18px;margin-left:-2px;border-radius:2px;background:var(--h3)}'
       '.sn{padding:10px 0;border-bottom:1px solid var(--line)}.sn:last-of-type{border-bottom:0}.snh{display:flex;justify-content:space-between;gap:8px;align-items:baseline}.snh small{white-space:nowrap}'
       '.sng{display:grid;grid-template-columns:repeat(4,1fr);gap:6px;margin-top:6px}.sng div{background:var(--h0);border-radius:10px;padding:6px 8px}.sng span{display:block;font-size:11px;color:var(--mute);line-height:1.2}.sng b{font-size:18px}'
       '.sc{margin:8px 0 2px}.sc svg{display:block;width:100%;height:auto}.sca{fill:var(--h1)}.scl{fill:none;stroke:var(--h3);stroke-width:2}'
       '@media(max-width:560px){.sng{grid-template-columns:repeat(2,1fr)}}'
       '.mapcard{padding:0;overflow:hidden}'
       '.mapbox{position:relative;height:min(74vh,700px);min-height:380px;background:#c9d8ec}#map{position:absolute;inset:0}'
       '.seg{display:inline-flex;background:var(--h0);border-radius:999px;padding:3px}.seg button{border:0;background:none;color:var(--ink);border-radius:999px;padding:8px 14px;font:600 14px system-ui,sans-serif;cursor:pointer;min-height:40px}'
       '.seg button[aria-pressed=true]{background:var(--brand);color:#fff;box-shadow:0 1px 3px #0000002a}'
       '.mapseg{position:absolute;left:10px;top:10px;z-index:2;background:var(--card);box-shadow:0 1px 5px #0000003a}'
       '.lgd{position:absolute;left:10px;bottom:10px;z-index:2;width:min(260px,calc(100% - 64px));padding:6px 10px 2px;border-radius:12px;background:var(--card);box-shadow:0 1px 5px #0000003a;opacity:.96}'
       '.lgh{display:flex;justify-content:space-between;font-size:12px;color:var(--mute)}.lgh b{color:var(--ink)}'
       '.lgb{height:8px;border-radius:4px;margin:4px 0 1px}.lgt{position:relative;height:15px;font-size:10.5px;color:var(--mute)}.lgt span{position:absolute;transform:translateX(-50%)}.lgt span:first-child{transform:none}.lgt span:last-child{transform:translateX(-100%)}'
       '.pick{position:absolute;left:8px;right:8px;bottom:8px;z-index:3;display:grid;grid-template-columns:1fr auto;gap:8px 12px;align-items:center;padding:12px 14px;border-radius:16px;background:var(--card);box-shadow:0 4px 18px #0000004d;max-width:420px;margin:0 auto}'
       '.snt{position:absolute;left:10px;top:58px;z-index:2;border:0;border-radius:999px;padding:7px 12px 7px 30px;min-height:34px;font:600 13px system-ui,sans-serif;color:var(--ink);background:var(--card);box-shadow:0 1px 5px #0000003a;cursor:pointer}'
       '.snt:before{content:"";position:absolute;left:11px;top:50%;width:11px;height:11px;margin-top:-6px;border-radius:3px;border:2px solid var(--mute);transform:rotate(45deg) scale(.85)}'
       '.snt[aria-pressed=true]{background:#0f766e;color:#fff}.snt[aria-pressed=true]:before{border-color:#fff;background:#5eead4}.snt[hidden]{display:none}'
       '.pv.sv3 span{font-size:18px}'
       '.snlg[hidden]{display:none}.snlg{display:flex;align-items:center;gap:3px;flex-wrap:wrap;font-size:10.5px;color:var(--mute);padding:3px 0 4px;border-top:1px solid var(--line);margin-top:2px}.snlg b{color:var(--ink);font-weight:600;margin-right:3px}.snlg i{display:inline-block;width:9px;height:9px;transform:rotate(45deg);margin:0 2px 0 5px;border-radius:1px}'
       '.pick[hidden]{display:none}.pick small{display:block}.pn{padding-right:24px}.pn b{font-size:17px}'
       '.pv{display:flex;gap:8px;grid-column:1/3}.pv span{flex:1;font-weight:700;font-size:20px;background:var(--h0);border-radius:10px;padding:4px 8px}.pv span.on{background:var(--h1);color:var(--h1t)}'
       '.pv i{display:block;font-style:normal;font-weight:400;font-size:11px;color:var(--mute)}.pv span.on i{color:inherit}'
       '.go{grid-row:1;grid-column:2;font-weight:700;white-space:nowrap;text-decoration:none;padding:8px 2px;margin-right:22px}'
       '.x{position:absolute;right:6px;top:6px;width:34px;height:34px;border:0;border-radius:50%;background:none;color:var(--mute);font:400 24px/1 system-ui,sans-serif;cursor:pointer}'
       '.regs{display:flex;gap:6px;padding:10px 12px;overflow-x:auto;scrollbar-width:none;-webkit-overflow-scrolling:touch}.regs::-webkit-scrollbar{display:none}'
       '.regs button{flex:none;border:1px solid var(--line);background:var(--card);color:var(--ink);border-radius:999px;padding:7px 13px;font:600 14px system-ui,sans-serif;cursor:pointer;min-height:40px}'
       '.regs button[aria-pressed=true]{background:var(--brand);border-color:var(--brand);color:#fff}'
       '.find{flex:none;border:1px solid var(--line);background:var(--card);color:var(--brand);border-radius:999px;padding:4px 12px;min-height:40px;font:600 12px system-ui,sans-serif;cursor:pointer}'
       '#still{display:block;width:100%;height:100%;background:#c9d8ec}@media(prefers-color-scheme:dark){#still{background:#0a1222}}.nogl{position:absolute;left:0;right:0;bottom:0;margin:0;padding:8px 12px;font-size:13px;background:var(--card);color:var(--mute)}'
       '.mapbox .maplibregl-ctrl-group button{width:40px;height:40px}.mapbox .maplibregl-ctrl-top-right{top:4px;right:4px}'
       '.mappage .hero{padding:8px 0 10px}.mappage .hero h1{font-size:22px;display:inline}.mappage .hero .sub{display:inline;margin-left:8px}.mappage .crumb{margin:0 0 2px}'
       '@media(prefers-color-scheme:dark){.mapbox{background:#0a1222}.mapbox .maplibregl-ctrl-group{background:#16223a}.mapbox .maplibregl-ctrl-group button+button{border-top-color:#2a3a5c}'
       '.mapbox .maplibregl-ctrl button .maplibregl-ctrl-icon{filter:invert(1)}.mapbox .maplibregl-ctrl-attrib{background:#16223acc;color:#c9d3e6}.mapbox .maplibregl-ctrl-attrib a{color:#c9d3e6}}'
       '@media(max-width:560px){main.wrap .mapcard{margin:0 -14px;border-radius:0;border-left:0;border-right:0;border-top:0}.mapbox{height:calc(100svh - 168px - env(safe-area-inset-bottom));min-height:340px}'
       '.mappage .hero h1{font-size:20px}.mappage .hero .sub{font-size:12px}.seg button{padding:8px 12px}}'
       '.top{margin:0;padding:0;list-style:none;counter-reset:t}.top li{display:flex;align-items:center;gap:10px;padding:8px 0;border-bottom:1px solid var(--line);counter-increment:t}.top li:last-child{border-bottom:0}'
       '.top li:before{content:counter(t);width:18px;color:var(--mute);font-size:13px;text-align:right}.top a{flex:1;text-decoration:none;font-weight:600}.top small{display:block;font-weight:400}'
       '.avy{border-left:4px solid #e0a400}.avy p{margin-bottom:0}.mut{color:var(--mute);font-size:13px}.near a{display:inline-block;margin:0 12px 6px 0}footer{color:var(--mute);font-size:13px;padding:6px 0 30px}'
'.kick{margin:0 0 4px;font-size:13px;opacity:.8;text-transform:uppercase;letter-spacing:.6px;font-weight:700}h1 .h1s{font-weight:600;opacity:.7;font-size:.6em;letter-spacing:0;margin-left:6px}'
       '.agree{display:flex;align-items:center;gap:8px;margin:12px 0 0;font-size:14px;color:#fff;text-decoration:none;opacity:.92}.agree b{font-weight:700}.agree i{width:10px;height:10px;border-radius:50%;flex:none;background:#22c55e}.agree.a2 i{background:#eab308}.agree.a3 i{background:#f97316}.agree:hover span{text-decoration:underline}'
       '.stats4{display:grid;grid-template-columns:repeat(4,1fr);gap:8px;margin:16px 0 0}.stats4 div{background:#ffffff17;border-radius:14px;padding:9px 12px}.stats4 .main{background:#2563eb}'
       '.stats4 span{display:block;font-size:11px;text-transform:uppercase;letter-spacing:.5px;opacity:.85;font-weight:700}.stats4 b{font-size:30px;line-height:1.1;font-weight:800}'
       '.save{display:inline-flex;align-items:center;gap:6px;border:1px solid #ffffff55;background:#ffffff14;color:#fff!important;border-radius:999px;padding:8px 16px;text-decoration:none;font:700 15px system-ui,sans-serif;margin-top:14px;cursor:pointer}.save[aria-pressed=true]{background:#fff;color:#0a0a0a!important}'
       '.sec{position:sticky;top:56px;z-index:5;display:flex;gap:6px;overflow-x:auto;scrollbar-width:none;padding:10px 0;background:var(--bg)}.sec::-webkit-scrollbar{display:none}'
       '.sec a{flex:none;text-decoration:none;font-weight:600;font-size:14px;color:var(--ink);background:var(--card);border:1px solid var(--line);border-radius:999px;padding:6px 13px}.sec a:hover{border-color:var(--brand)}'
       'main .card[id]{scroll-margin-top:118px}'
       '.bars{display:grid;grid-template-columns:repeat(15,1fr);gap:3px;align-items:end;min-height:150px;margin:10px 0 6px}.bars div{display:flex;flex-direction:column;align-items:center;justify-content:flex-end;min-width:0}'
       '.bars i{display:block;width:100%;max-width:30px;border-radius:5px 5px 2px 2px;background:var(--h0)}.bars .b1{background:#8cc4ff}.bars .b2{background:#45a0f0}.bars .b3{background:#2563eb}.bars .b4{background:#7c5cff}.bars .b5{background:#d946ef}'
       '.q1{background:#2563eb!important}.q2{background:#8ab8f5!important}.q3{background:#8e8a80!important}.q0{background:repeating-linear-gradient(135deg,#c9ccd3 0 3px,#e2e4e8 3px 6px)!important}'
       '@media(prefers-color-scheme:dark){.q1{background:#4f86ff!important}.q2{background:#a9c7f5!important}.q3{background:#77716a!important}.q0{background:repeating-linear-gradient(135deg,#3a3a40 0 3px,#2a2a2e 3px 6px)!important}}'
       '.tline{position:relative;height:74px;margin:6px 0 4px}.tline svg{position:absolute;left:0;right:0;top:15px;width:100%;height:44px;overflow:visible}'
       '.tline .hl,.tline .ll{fill:none;stroke-width:2.25;vector-effect:non-scaling-stroke;stroke-linejoin:round;stroke-linecap:round}.tline .hl{stroke:#ea580c}.tline .ll{stroke:#0e7490}'
       '.tline .frz{stroke:var(--mute);stroke-width:1;stroke-dasharray:3 3;vector-effect:non-scaling-stroke;opacity:.6}'
       '.tg{position:absolute;inset:0;display:grid;grid-template-columns:repeat(15,1fr);gap:3px}.tg div{display:flex;flex-direction:column;justify-content:space-between;align-items:center;min-width:0;font-size:11px;font-weight:600;line-height:1}'
       '.tg .th{color:#c2410c}.tg .tlo{color:#0e7490}@media(prefers-color-scheme:dark){.tg .th{color:#fb923c}.tg .tlo{color:#22d3ee}.tline .hl{stroke:#fb923c}.tline .ll{stroke:#22d3ee}}'
       '.qkey{display:flex;flex-wrap:wrap;gap:4px 12px;font-size:12px;color:var(--mute);margin:4px 0 8px}.qkey span{display:inline-flex;align-items:center;gap:5px;white-space:nowrap}.qkey i{width:11px;height:11px;border-radius:3px;display:inline-block}'
       '.qkey .kh,.qkey .kl{height:3px;width:14px;border-radius:2px}.qkey .kh{background:#ea580c}.qkey .kl{background:#0e7490}'
       '@media(max-width:560px){.tg{gap:2px}.tg div{font-size:9.5px;letter-spacing:-.3px}}'
       '.bars em{font-style:normal;font-size:12px;font-weight:800;min-height:16px}.bars small{font-size:10.5px;line-height:1.15;text-align:center;margin-top:3px}.bars small b{display:block;color:var(--ink);font-weight:600}'
       '.stats4 s{text-decoration:none}.bars .ws{display:none}.bars .lo i,.bars .lo em{opacity:.5}.bars .tdy small,.bars .tdy small b{color:#1d4ed8}.skill{display:flex;justify-content:space-between;font-size:12px;color:var(--mute);border-top:1px solid var(--line);padding-top:4px;margin-top:2px}'
       '@media(max-width:560px){.stats4{gap:6px}.stats4 div{padding:7px 8px}.stats4 b{font-size:22px}.stats4 span{font-size:10px;letter-spacing:.2px}.sec{top:52px}main .card[id]{scroll-margin-top:110px}.bars{gap:2px;min-height:130px}.bars em{font-size:10.5px}.bars small{font-size:9.5px}.stats4 s{display:none}.bars .ws{display:inline}.bars .wl{display:none}.bars .tdy .wl{display:inline;font-size:8.5px}.bars .tdy .ws{display:none}}'
       '@media(max-width:700px){.sec{top:52px}}'
       '.rkh{display:grid;grid-template-columns:22px 1fr 84px 56px 48px;gap:10px;font-size:12px;color:var(--mute);font-weight:600;padding:0 0 6px;border-bottom:1px solid var(--line)}.rkh span:nth-child(n+4){text-align:right}'
       '.rk{list-style:none;margin:0;padding:0;counter-reset:r}.rk li{counter-increment:r;border-bottom:1px solid var(--line)}.rk li:last-child{border-bottom:0}'
       '.rk a{display:grid;grid-template-columns:22px 1fr 84px 56px 48px;gap:10px;align-items:center;padding:9px 0;text-decoration:none;color:var(--ink)}.rk a:hover .rn{color:var(--brand)}'
       '.rn{font-weight:700;min-width:0;overflow:hidden;text-overflow:ellipsis}.ri:before{content:counter(r)}.ri{color:var(--mute);font-size:13px}.rn small{display:block;font-weight:400}'
       '.sp{display:flex;align-items:flex-end;gap:2px;height:28px}.sp i{flex:1;border-radius:2px 2px 1px 1px;background:var(--h0);min-height:2px}.sp .b1{background:#8cc4ff}.sp .b2{background:#45a0f0}.sp .b3{background:#2563eb}.sp .b4{background:#7c5cff}.sp .b5{background:#d946ef}'
       '.r5{justify-self:end;font-size:15px}.r15{text-align:right;color:var(--mute);font-weight:600}.rkh .sp{height:auto;display:block}'
       '@media(prefers-color-scheme:dark){.bars .tdy small,.bars .tdy small b{color:#7aa7ff}}'
       '.rkh span{white-space:nowrap}@media(max-width:420px){.rkh,.rk a{grid-template-columns:18px 1fr 52px 46px 44px;gap:6px}.r5{font-size:14px}.rkh{font-size:11px}}'
       '.nl{display:flex;flex-wrap:wrap;gap:8px;margin:10px 0 6px}.nl a{display:inline-flex;align-items:center;min-height:40px;padding:8px 14px;border-radius:999px;border:1px solid var(--line);color:inherit;text-decoration:none;font-weight:600;font-size:14px}.nl a:hover{border-color:var(--brand);color:var(--brand)}''.sl{font-size:14px;line-height:2}.sl a{margin-right:12px;white-space:nowrap}.cols>.mut{margin:4px 2px 14px}''.ha .save{margin-top:14px}''@media(max-width:700px){.sec a{padding:9px 14px}.rl a{min-height:44px}.save{min-height:44px}summary{padding:10px 0}}''@media(min-width:1024px){.wrap{max-width:1200px;padding:0 24px}''.two{display:grid;grid-template-columns:minmax(0,1fr) 360px;gap:0 22px;align-items:start}.two .card{margin:0 0 16px}.sec{padding:12px 0 14px}''.hg{display:grid;grid-template-columns:minmax(0,1fr) minmax(0,600px);grid-template-areas:"t s" "a s";gap:0 40px;align-items:center}.hg .ht{grid-area:t;align-self:end}.hg .stats4{grid-area:s;margin:0}.hg .ha{grid-area:a;align-self:start}''.hero{padding:26px 0 30px}h1{font-size:36px}.stats4 b{font-size:34px}.stats4 div{padding:12px 14px}.bars{min-height:190px}.card{padding:18px 20px}.rkh,.rk a{grid-template-columns:24px 1fr 180px 64px 56px;gap:14px}.sp{height:34px;gap:3px}}'
       '@media(max-width:560px){h1{font-size:25px}.stat b{font-size:22px}.stat{padding:8px 10px}table{font-size:13px}th,td{padding:6px 4px}}')


def wk(d):
    return date.fromisoformat(d).strftime('%a %b %-d')


# Official avalanche centers we link to (links only, no data used). Utah and Colorado each have
# one statewide public center; elsewhere we send people to the national directories rather than
# guess which center covers a spot.
CANADA = {'AB', 'BC', 'MB', 'NB', 'NL', 'NS', 'NT', 'NU', 'ON', 'PE', 'QC', 'SK', 'YT'}
AVY = {'UT': ('Utah Avalanche Center', 'https://utahavalanchecenter.org/'),
       'CO': ('Colorado Avalanche Information Center', 'https://avalanche.state.co.us/forecasts')}


RESORT_LINKS = [('report', 'Snow report'), ('lifts', 'Lifts and terrain'), ('cams', 'Webcams'), ('roads', 'Roads and parking'), ('parking', 'Parking'), ('site', 'Website')]


def resort_card(lk, p):
    """'From the resort' card: plain links to the ski area's own website (resort_links.json). Links only: we show
    none of the resort's own numbers, text or images, and say we are not affiliated."""
    if not lk:
        return ''
    seen, items = set(), ''
    for key, label in RESORT_LINKS:
        url = lk.get(key)
        if not url or url in seen or (key == 'parking' and 'roads' in lk):
            continue
        seen.add(url)
        items += f'<a href="{esc(url)}" target="_blank" rel="noopener external">{label}<span aria-hidden="true"> ↗</span></a>'
    n = esc(p['n'])
    lead = (f'Lift status, cameras and the resort’s own snow report, on {n}’s website.' if len(seen) > 1
            else f'For lift status and the resort’s own conditions, see {n}’s website.')
    return (f'<section class="card" id="resort"><h2>From {n}</h2><p class="lead">{lead}</p>'
            f'<div class="rl">{items}</div><p class="mut">These links open {n}’s own website. Whiteroom isn’t affiliated with {n}, '
            'and the resort’s reported snow can differ from our forecast.</p></section>')


def avy_card(p):
    st = p.get('st', '')
    if st in AVY:
        name, url = AVY[st]
        how = f'read the official forecast from the <a href="{url}" rel="noopener">{name}</a>'
    elif st in CANADA:
        how = 'read the official forecast on <a href="https://avalanche.ca/map" rel="noopener">Avalanche Canada’s map</a>'
    else:
        how = 'find the avalanche center for this area in the <a href="https://avalanche.org/us-avalanche-centers/" rel="noopener">list of US avalanche centers</a> and read its forecast'
    return (f'<section class="card avy"><h2>Heading into the backcountry?</h2><p>Whiteroom forecasts snowfall, not avalanche danger. '
            f'Before you leave the ski area boundary, {how}.</p></section>')


import chrome
CHROME_V = hashlib.sha1(open(os.path.join(HERE, "chrome.css"), "rb").read()).hexdigest()[:8]


def shell(title, desc, path, body, depth=1, hero='', head='', cls='', active=''):
    up = '../' * depth or './'
    return f'''<!doctype html>
<html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>{esc(title)}</title><meta name="description" content="{esc(desc)}">
<link rel="canonical" href="{SITE}/{path}"><link rel="icon" href="{up}logo.svg"><link rel="manifest" href="{up}manifest.webmanifest"><link rel="apple-touch-icon" href="{up}icon.png"><meta name="theme-color" content="#0a0a0a">
<meta property="og:title" content="{esc(title)}"><meta property="og:description" content="{esc(desc)}"><meta property="og:type" content="website">
<meta property="og:url" content="{SITE}/{path}"><meta property="og:image" content="{SITE}/og-image.png"><meta name="twitter:card" content="summary_large_image">
<style>{CSS}</style><link rel="stylesheet" href="{up}chrome.css?v={CHROME_V}">{head}
<body class="{cls}">{chrome.appbar(up, active)}<header class="hero"><div class="wrap">{hero}</div></header>
<main class="wrap">{body}</main>
<footer class="wrap"><a href="{up}map.html">Snow map</a> · <a href="{up}about.html">About and data sources</a> · <a href="{up}privacy.html">Privacy</a> · <a href="{up}terms.html">Terms</a> · Ski area locations © <a href="https://www.openstreetmap.org/copyright">OpenStreetMap contributors</a></footer>
{chrome.tabbar(up, active)}
<script>if('serviceWorker'in navigator)navigator.serviceWorker.register('{up}sw.js').catch(()=>{{}});document.querySelectorAll('time.upd').forEach(e=>{{const d=new Date(e.getAttribute('datetime'));if(!isNaN(d))e.textContent=d.toLocaleString([],{{month:'short',day:'numeric',hour:'numeric',minute:'2-digit'}})}})</script>'''


def quality(r, est=None):
    """Snow quality from the snow-to-liquid ratio (inches of snow per inch of water): display only, no forecast change.
    r is the NBM's ratio; where it has none, est is our own estimate from forecast temperature (same colours)."""
    if r is None and est is None:
        return 'q0', 'no ratio'
    v = r if r is not None else est
    c, n = ('q1', 'light and dry') if v >= 15 else ('q2', 'medium') if v >= 10 else ('q3', 'heavy and wet')
    return c, n


def temps15(dates, ti, n, wx, pid):
    """Daily high and low temperature as two lines under the bar chart, with the numbers in rows above and below."""
    hl = [(wx_day(wx, pid, dates[ti + i]) or [None, None])[:2] for i in range(n)]
    vals = [t for pair in hl for t in pair if t is not None]
    if len(vals) < 4:
        return ''
    lo_t, hi_t = min(vals), max(vals)
    span = max(hi_t - lo_t, 10)
    y = lambda t: round(3 + 34 * (1 - (t - lo_t) / span), 2)
    def line(k, cls):
        segs, cur = [], []
        for i, pair in enumerate(hl):
            if pair[k] is None:
                if len(cur) > 1:
                    segs.append(cur)
                cur = []
            else:
                cur.append(f'{i * 10 + 5},{y(pair[k])}')
        if len(cur) > 1:
            segs.append(cur)
        return ''.join(f'<polyline class="{cls}" points="{" ".join(c)}"/>' for c in segs)
    frz = f'<line class="frz" x1="0" x2="150" y1="{y(32)}" y2="{y(32)}"/>' if lo_t < 32 < lo_t + span else ''
    cells = ''.join(f'<div title="{wk(dates[ti + i])}: high {"–" if a is None else f"{a}°F"}, low {"–" if b is None else f"{b}°F"}">'
                    f'<span class="th">{"" if a is None else a}</span><span class="tlo">{"" if b is None else b}</span></div>' for i, (a, b) in enumerate(hl))
    return (f'<div class="tline" role="img" aria-label="Daily high and low temperature, °F"><svg viewBox="0 0 150 40" preserveAspectRatio="none" aria-hidden="true">'
            f'{frz}{line(0, "hl")}{line(1, "ll")}</svg><div class="tg">{cells}</div></div>')


QKEY = ('<div class="qkey"><span><i class="q1"></i>Light, dry</span><span><i class="q2"></i>Medium</span><span><i class="q3"></i>Heavy, wet</span>'
        '<span><i class="q0"></i>No ratio</span><span><i class="kh"></i>High °F</span><span><i class="kl"></i>Low °F</span></div>')


def bars15(dates, days, ti, wx=None, pid=None, tz=None):
    """15-day snowfall bar chart as plain HTML (no script needed). Days after 7 are shown faded: low skill.
    Bar colour is snow quality from our snow-to-liquid ratio; a temperature strip sits under the bars."""
    top = max([6.0] + [x or 0 for x in days])
    out = ''
    for i, v in enumerate(days):
        if ti + i >= len(dates):
            break
        d = date.fromisoformat(dates[ti + i])
        h = 0 if v is None else max(3, round(118 * min(v, top) / top))
        w = wx_day(wx, pid, dates[ti + i]) if pid else None
        bc, qn = quality(w[5] if w else None, w[6] if w and len(w) > 6 else None)
        if v is None or v < 0.5:
            bc, qn = '', ''
        cls = 'lo' if i >= 7 else ''
        lab = f'<span class="wl">{d:%a}</span><span class="ws">{d.strftime("%a")[0]}</span>'
        num = f'{round(v)}' if v is not None and v >= 1 else ''
        out += (f'<div class="{cls}" data-d="{dates[ti + i]}" title="{wk(dates[ti + i])}: {0 if v is None else v:.1f} in{", " + qn if qn else ""}"><em>{num}</em><i class="{bc}" style="height:{h}px"></i>'
                f'<small>{lab}<b>{d.day}</b></small></div>')
    # the page is built in UTC, so mark "Today" by the ski area's own time zone (its forecast days are local to it)
    js = ("<script>(()=>{const k=new Date().toLocaleDateString('en-CA',{timeZone:'"+(tz or 'America/Denver')+"'});"
          "const c=document.querySelector('.bars [data-d=\"'+k+'\"]');if(c){c.classList.add('tdy');c.querySelector('.wl').textContent='Today'}})()</script>")
    n = min(len(days), len(dates) - ti)
    tl = temps15(dates, ti, n, wx, pid) if pid else ''
    skill = '<div class="skill"><span>Days 1–7</span><span>Days 8–15: trends only, low skill</span></div>'
    return f'<div class="bars" role="img" aria-label="Daily snowfall for the next 15 days, coloured by snow quality">{out}</div>{skill}{tl}{QKEY if pid else ""}{js}'


def heat(v):
    return '' if v is None or v < 1 else ' h1' if v < 4 else ' h2' if v < 8 else ' h3' if v < 12 else ' h4' if v < 18 else ' h5'


def main():
    fc = json.load(open(os.path.join(HERE, 'forecast.json')))
    places = json.load(open(os.path.join(HERE, 'places.json')))['places']
    dates = fc['dates']
    ti = 15
    wpath = os.path.join(HERE, 'weather.json')
    wx = json.load(open(wpath)) if os.path.exists(wpath) else None   # daily weather; pages still build without it
    if wx:   # home page cards only need high, low and snow ratio: a smaller file than weather.json
        k = wx['keys']
        ih, il, ir = k.index('high_f'), k.index('low_f'), k.index('snow_ratio')
        ie = k.index('snow_ratio_est') if 'snow_ratio_est' in k else None
        os.makedirs(OUT, exist_ok=True)
        json.dump({'dates': wx['dates'], 'p': {i: [a[ih], a[il], a[ir]] + ([a[ie]] if ie is not None else []) for i, a in wx['p'].items()}},
                  open(os.path.join(OUT, 'wx15.json'), 'w'), separators=(',', ':'))
    rpath = os.path.join(HERE, 'ranges.json')
    rg = json.load(open(rpath)) if os.path.exists(rpath) else None   # low/likely/high; pages still build without it
    lpath = os.path.join(HERE, 'resort_links.json')
    links = json.load(open(lpath))['p'] if os.path.exists(lpath) else {}   # resorts' own websites (links only)
    spath = os.path.join(HERE, 'snotel.json')
    sn = json.load(open(spath)) if os.path.exists(spath) else None   # SNOTEL season history; pages still build without it
    fresh = (date.today() - timedelta(days=3)).isoformat()   # skip stations that stopped reporting
    stations = [p for p in places if p['k'] == 's' and sn and (sn['s'].get(p['id']) or {}).get('dt', '') >= fresh]
    os.makedirs(os.path.join(OUT, 'snow'), exist_ok=True)
    os.makedirs(os.path.join(OUT, 'state'), exist_ok=True)
    # shown in UTC for crawlers; the footer script rewrites it in the visitor's own time zone
    # cache-buster so visitors get the new chart.js right after a deploy instead of a stale copy
    ver = hashlib.sha1(open(os.path.join(HERE, 'chart.js'), 'rb').read()).hexdigest()[:8]
    upd = f"<time class=\"upd\" datetime=\"{esc(fc['updated'])}\">{esc(fc['updated'].replace('T', ' '))}</time>"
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
        title = f'{p["n"]} Snow Forecast: 15-Day Snowfall | Whiteroom'
        desc = f'Free 15-day snow forecast for {p["n"]}, {st}: about {n5}" in the next 5 days and {n15}" over 15 days. Updated several times a day from NOAA models.'
        rows = ''.join(day_row(dates[ti + i], days[i], wx_day(wx, p['id'], dates[ti + i])) for i in range(15) if ti + i < len(dates))
        near = sorted([(q, w) for q, w in by_state_all(resorts, p['st']) if q['id'] != p['id']], key=lambda t: (t[0]['la'] - p['la']) ** 2 + (t[0]['lo'] - p['lo']) ** 2)[:8]
        nl = ''.join(f'<a href="{q["id"]}.html">{esc(q["n"])}</a>' for q, _ in near)
        elev = f'{p["e"]:,} ft ' if p['e'] else ''
        y1 = v[ti - 1] if ti >= 1 else None
        kind = 'Ski area'
        hero = f'''<div class="hg"><div class="ht"><p class="kick">{kind} · {elev + "· " if elev else ""}{esc(st)}</p>
<h1>{esc(p["n"])}<span class="h1s">snow forecast</span></h1>
<p class="sub">Updated {upd}</p></div>
<div class="stats4"><div><span>Yesterday</span><b>{"–" if y1 is None else f"{round(y1)}"}{"" if y1 is None else '"'}</b></div><div class="main"><span><s>Next </s>5 days</span><b>{n5}"</b></div><div><span><s>Next </s>10 days</span><b>{n10}"</b></div><div><span><s>Next </s>15 days</span><b>{n15}"</b></div></div>
<div class="ha">{agree_line(rg, p)}<a class="save" href="../?add={p["id"]}" data-id="{p["id"]}" aria-pressed="false">☆ Save to My places</a></div></div>'''
        rc, sc = range_card(rg, p), snow_card(sn, stations, p)
        rc = rc.replace('<section class="card">', '<section class="card" id="range">', 1)
        sc = sc.replace('<section class="card">', '<section class="card" id="measured">', 1)
        lc = resort_card(links.get(p['id']), p)
        tabs = [('days', '15 days'), ('hours', 'Hourly')] + ([('measured', 'Measured')] if sc else []) + ([('range', 'Storm range')] if rc else []) + ([('resort', 'Resort')] if lc else []) + [('avy', 'Avalanche')]
        nav = '<nav class="sec" aria-label="On this page">' + ''.join(f'<a href="#{a}">{t}</a>' for a, t in tabs) + '</nav>'
        biggest = f'The biggest day is {wk(dates[ti + k])} at about {round(days[k] or 0)}".' if (days[k] or 0) >= 1 else 'No day in the next 15 looks snowy yet.'
        body = f'''{nav}
<div class="two"><div class="colm">
<section class="card" id="days"><h2>Next 15 days</h2><p class="lead">{esc(p["n"])} is forecast to get about <b>{n5}"</b> in the next 5 days and <b>{n15}"</b> over 15 days. {biggest}</p>
{bars15(dates, days, ti, wx, p['id'], p.get('tz'))}
<details><summary>Day by day: snow ratio, temperatures, wind and snow level</summary>
<div class="tw"><table><tr><th>Day</th><th>Snow</th><th>Ratio</th><th>High / low</th><th>Wind</th><th>Snow level</th></tr>{rows}</table></div>
<p class="mut">Snow is inches per day, converted from model liquid precipitation with a temperature-based snow ratio. Ratio is inches of snow per inch of water (higher is lighter, drier snow).
Temperatures are °F at the forecast point's elevation, from 6-hourly model values, so highs and lows are approximate. Wind is the strongest 10 m wind in mph, with gusts in brackets.
Snow level is the height where rain turns to snow while it's precipitating. Ratio, gusts and snow level come from the National Blend of Models and run about 10 days out; a ratio with ~ is our own estimate from the temperature.</p></details>
<p class="mut">Bar colour is snow quality from our snow-to-liquid ratio: light and dry is 15 or more inches of snow per inch of water, medium is 10 to 15, heavy and wet is under 10. The ratio comes from the National Blend of Models, which only gives one on days it expects real precipitation, out to about 10 days. On other days the colour is our own estimate from the forecast temperature, using a snow-to-liquid curve we measured at Utah snow boards; it's an average, so it rarely calls a day light and dry. Striped bars have neither. The lines are each day's high and low in °F at the forecast point's elevation; the dashed line is freezing.</p>
<p class="mut">Days beyond about 7 are low-skill: use them for trends, not totals. The forecast point is a smoothed model grid cell, so conditions at the lifts can differ. Not an avalanche forecast.</p></section>
<section class="card" id="hours"><h2>Next 3 days, hour by hour</h2><div id="hourly" data-id="{p["id"]}"><small>Loading the hourly forecast…</small></div></section>
{sc}
</div><aside class="cols" aria-label="More about {esc(p["n"])}">
{rc}
{lc}
{avy_card(p).replace('<section class="card avy">', '<section class="card avy" id="avy">', 1)}
<section class="card" id="near"><h2>Nearby in {esc(st)}</h2><div class="nl">{nl}</div>
<p class="mut"><a href="../state/{p["st"].lower()}.html">All {esc(st)} ski areas</a> · <a href="../map.html#{p["id"]}">{esc(p["n"])} on the snow map</a></p></section>
</aside></div>
<script src="../chart.js?v={ver}"></script><script>ppHourly(document.getElementById('hourly'),'../hourly/{p["id"]}.json')</script>
<script>(()=>{{const b=document.querySelector('.save');if(!b)return;const id=b.dataset.id;let f=[];try{{f=JSON.parse(localStorage.getItem('fav')||'[]')}}catch(e){{return}}
const show=()=>{{const on=f.includes(id);b.setAttribute('aria-pressed',on);b.textContent=on?'★ Saved to My places':'☆ Save to My places'}};show();
b.addEventListener('click',e=>{{e.preventDefault();f=f.includes(id)?f.filter(x=>x!==id):[...f,id];try{{localStorage.setItem('fav',JSON.stringify(f))}}catch(e){{}}show()}})}})()</script>'''
        open(os.path.join(OUT, 'snow', p['id'] + '.html'), 'w').write(shell(title, desc, f'snow/{p["id"]}.html', body, hero=hero))
        urls.append(f'{SITE}/snow/{p["id"]}.html')
    for st, lst in by_state.items():
        name = NAMES.get(st, st)
        lst.sort(key=lambda t: (-round(sm(t[1][ti:ti + 5])), -sm(t[1][ti:ti + 15])))  # ties on the shown 5-day total fall back to 15 days
        def spark(days):
            top = max([4.0] + [x or 0 for x in days])
            return ''.join(f'<i class="{"" if (x or 0) < 1 else "b1" if x < 4 else "b2" if x < 8 else "b3" if x < 12 else "b4" if x < 18 else "b5"}" style="height:{0 if x is None else max(2, round(26 * min(x, top) / top))}px"></i>' for x in days)
        rows = ''.join(
            f'<li><a href="../snow/{p["id"]}.html"><span class="ri"></span><span class="rn">{esc(p["n"])}<small>{f"{p[chr(101)]:,} ft" if p["e"] else ""}</small></span>'
            f'<span class="sp" aria-hidden="true">{spark(v[ti:ti + 10])}</span>'
            f'<span class="r5 chip{heat(sm(v[ti:ti + 5]) / 2)}">{round(sm(v[ti:ti + 5]))}"</span><span class="r15">{round(sm(v[ti:ti + 15]))}"</span></a></li>'
            for p, v in lst)
        title = f'{name} Ski Area Snow Forecasts: 15-Day Snowfall | Whiteroom'
        desc = f'Free 15-day snowfall forecasts for {len(lst)} ski areas in {name}, ranked by the most snow in the next 5 days.'
        best_p, best_v = lst[0]
        others = ' '.join(f'<a href="{o.lower()}.html">{esc(NAMES.get(o, o))}</a>' for o in sorted(by_state, key=lambda x: NAMES.get(x, x)) if o != st)
        body = (f'<div class="two"><div class="colm"><section class="card"><div class="rkh"><span></span><span>Ski area</span><span class="sp">10 days</span><span>5 days</span><span>15 days</span></div>'
                f'<ol class="rk">{rows}</ol></section></div><aside class="cols" aria-label="More">'
                f'<section class="card"><h2>On the snow map</h2><p class="lead">See where the snow lines up across {esc(name)} over the next 1, 3 and 5 days.</p>'
                f'<div class="nl"><a href="../map.html#{best_p["id"]}">Open the snow map</a></div></section>'
                '<p class="mut">Automated estimates from NOAA and ECMWF models. Days beyond about 7 are low skill. Not for avalanche or safety decisions.</p>'
                f'<section class="card"><h2>Other states and provinces</h2><p class="sl">{others}</p></section></aside></div>')
        top5 = round(sm(best_v[ti:ti + 5]))
        lead = f'Most snow in the next 5 days: <b>{esc(best_p["n"])}, {top5}"</b>' if top5 >= 1 else 'No big snow in the next 5 days yet'
        hero = (f'<p class="kick">{len(lst)} ski area{"s" if len(lst) != 1 else ""}</p><h1>{esc(name)}<span class="h1s">snow forecasts</span></h1>'
                f'<p class="sub">{lead} · updated {upd}</p>')
        open(os.path.join(OUT, 'state', st.lower() + '.html'), 'w').write(shell(title, desc, f'state/{st.lower()}.html', body, hero=hero))
        urls.append(f'{SITE}/state/{st.lower()}.html')
    if map_page(fc, places, resorts, sm, ti, upd, sn, stations):
        urls.append(SITE + '/map.html')
    day = fc['updated'][:10]
    open(os.path.join(OUT, 'sitemap.xml'), 'w').write(
        '<?xml version="1.0" encoding="UTF-8"?><urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">'
        + ''.join(f'<url><loc>{u}</loc><lastmod>{day}</lastmod></url>' for u in urls) + '</urlset>')
    open(os.path.join(OUT, 'robots.txt'), 'w').write(f'User-agent: *\nAllow: /\nSitemap: {SITE}/sitemap.xml\n')
    links = ' '.join(f'<a href="state/{st.lower()}.html">{esc(NAMES.get(st, st))}</a>' for st in sorted(by_state, key=lambda s: NAMES.get(s, s)))
    idx = open(os.path.join(HERE, 'index.html')).read()
    idx = idx.replace('<!--RESORT_LINKS-->', f'<nav class="all" aria-label="Ski areas by state"><b>Ski areas by state or province:</b> {links}</nav>')
    idx = idx.replace('https://powpatrol.pages.dev', SITE)
    idx = idx.replace('src="chart.js"', f'src="chart.js?v={ver}"')
    idx = chrome.fill(idx.replace('chrome.css"', f'chrome.css?v={CHROME_V}"'), './', 'home')
    open(os.path.join(OUT, 'index.html'), 'w').write(idx)
    for name, act in (('about.html', 'about'), ('terms.html', ''), ('privacy.html', '')):
        page = open(os.path.join(HERE, name)).read().replace('chrome.css"', f'chrome.css?v={CHROME_V}"')
        open(os.path.join(OUT, name), 'w').write(chrome.fill(page, './', act))
    print('pages:', len(resorts), 'states:', len(by_state))


# Map regions: the view frames every ski area in these states/provinces (first one is the default view)
# (US states only where Canada would pull the frame past the north edge of NOAA's grid)
# terrain tiles' extent (printed by tools/make_hillshade_tiles.py), so the map never asks for tiles that don't exist
HS_BOUNDS = [-129.375, 24.527, -61.875, 54.162]
HS8_BOUNDS = [-125.156, 30.751, -102.656, 50.736]   # tiles/hs8: zoom 8 detail for the West (make_hillshade_tiles.py 8 -125 31 -103 50)
REGIONS = [('West', 'WA OR CA NV ID MT WY UT CO AZ NM'), ('Utah', 'UT'), ('Colorado', 'CO'), ('Tahoe & Sierra', 'CA NV'),
           ('Northwest', 'WA OR ID'), ('Northern Rockies', 'MT WY ID'), ('Alaska', 'AK'), ('Northeast', 'ME NH VT NY MA CT PA'), ('All', '')]


def map_page(fc, places, resorts, sm, ti, upd, sn=None, stations=()):
    """map.html: the snow map, drawn by map.js with MapLibre GL JS (vendor/maplibre, BSD-3-Clause). Layers: shaded terrain
    (tiles/hs from tools/make_hillshade_tiles.py, AWS Terrain Tiles), snowfall for the next 24 h / 3 days / 5 days
    (snowmap-*.webp from build_forecast.py, NOAA NBM), land, lines and towns (map_geo.json from tools/make_map_geo.py,
    Natural Earth, public domain) and our own forecast for each ski area. Everything is served from this site.
    Skipped if the forecast build didn't make the pictures."""
    mpath = os.path.join(HERE, 'snowmap.json')
    if not os.path.exists(mpath):
        print('map page skipped: no snowmap.json')
        return False
    m = json.load(open(mpath))
    if not m.get('win') or 'bounds' not in m or not all(os.path.exists(os.path.join(HERE, w['f'])) for w in m['win'].values()):
        print('map page skipped: snowmap pictures missing or from the old map')
        return False
    dots = [[p['id'], p['n'], p['st'], round(p['lo'], 4), round(p['la'], 4)] + [round(sm(v[ti:ti + k])) for k in (1, 3, 5)] for p, v in resorts]
    regs = []
    for name, sts in REGIONS:
        pts = [(d[3], d[4]) for d in dots if not sts or d[2] in sts.split()]
        if not sts or not pts:
            box = [-126, 24, -66, 50]
        else:
            xs, ys = [x for x, _ in pts], [y for _, y in pts]
            pad = max(max(xs) - min(xs), max(ys) - min(ys)) * .06 + .3
            box = [round(min(xs) - pad, 2), round(min(ys) - pad, 2), round(max(xs) + pad, 2), round(max(ys) + pad, 2)]
        regs.append([name, box])
    stops = m['stops']
    lo, hi = math.log(stops[0][0]), math.log(stops[-1][0])
    grad = ','.join(f'{c} {100 * (math.log(x) - lo) / (hi - lo):.1f}%' for x, c in stops)
    ticks = ''.join(f'<span style="left:{100 * (math.log(x) - lo) / (hi - lo):.1f}%">{x}"</span>' for x, _ in stops if x in (1, 3, 6, 12, 24, 60))
    ver = lambda f: hashlib.sha1(open(os.path.join(HERE, f), 'rb').read()).hexdigest()[:8]
    win = {k: f"{w['f']}?v={ver(w['f'])}" for k, w in m['win'].items()}
    cfg = {'d': dots, 'r': regs, 's': NAMES, 'win': win, 'b': m['bounds'], 'hsb': HS_BOUNDS, 'stops': stops,
           'geo': f"map_geo.json?v={ver('map_geo.json')}"}
    # sharp snowfall bands (vector), when every window has them
    if all(w.get('v') and os.path.exists(os.path.join(HERE, w['v'])) for w in m['win'].values()):
        cfg['vec'] = {k: f"{w['v']}?v={ver(w['v'])}" for k, w in m['win'].items()}
        akw = (m.get('ak') or {}).get('win') or {}
        if akw and all(os.path.exists(os.path.join(HERE, w['v'])) for w in akw.values()):   # Alaska: NOAA NBM's Alaska grid
            cfg['vak'] = {k: f"{w['v']}?v={ver(w['v'])}" for k, w in akw.items()}
    if os.path.isdir(os.path.join(HERE, 'tiles', 'hs8')):
        cfg['hs8'] = HS8_BOUNDS
    # measured snow at SNOTEL stations (USDA NRCS, public domain), a layer the visitor can switch on; its own file so the
    # map doesn't wait for it: [id, name, state, lon, lat, elevation ft, depth in, 3-day depth change, % of median water, date]
    rows = []
    for q in stations:
        r = sn['s'][q['id']]
        d, w = r.get('d') or [], r.get('w') or []
        if not d or d[-1] is None:
            continue
        c3 = None if len(d) < 4 or d[-4] is None else round(d[-1] - d[-4])
        # % of median only where the usual snow is at least an inch of water: a 0.1" median turned 1" into "1000%"
        pct = round(100 * w[-1] / r['wm']) if w and w[-1] is not None and (r.get('wm') or 0) >= 1 else None
        rows.append([q['id'], q['n'], q['st'], round(q['lo'], 4), round(q['la'], 4), q['e'], round(d[-1]), c3, pct, r.get('dt')])
    if rows:
        blob = json.dumps({'s': rows}, separators=(',', ':'))
        open(os.path.join(OUT, 'stations.json'), 'w').write(blob)
        cfg['sn'] = 'stations.json?v=' + hashlib.sha1(blob.encode()).hexdigest()[:8]
    cyc = datetime.strptime(m['cycle'], '%Y-%m-%dT%HZ').replace(tzinfo=timezone.utc).isoformat().replace('+00:00', 'Z')
    hero = '<h1>Snow map</h1><p class="sub">Updated ' + upd + '</p>'
    body = f'''<section class="card mapcard">
<div class="mapbox" id="mb"><div id="map" role="region" aria-label="Map of forecast snowfall. Use the list below the map for the same numbers."></div>
<div class="seg mapseg" id="wins" role="group" aria-label="Snowfall for the next"><button type="button" data-w="24" aria-pressed="false">24 hr</button><button type="button" data-w="72" aria-pressed="false">3 days</button><button type="button" data-w="120" aria-pressed="true">5 days</button></div>
<div class="lgd"><div class="lgh"><b id="lgt">Next 5 days</b><span>inches</span></div><div class="lgb" style="background:linear-gradient(90deg,{grad})"></div><div class="lgt">{ticks}</div><div class="snlg" id="snlg" hidden></div></div>
<button type="button" class="snt" id="snt" aria-pressed="false" hidden>Snow stations</button>
<div class="pick" id="pick" aria-live="polite" hidden></div></div>
<div class="regs" id="regs" role="group" aria-label="Jump to"></div></section>
<section class="card"><h2 id="toph">Most snow in this view</h2><p class="lead">From our forecast for each ski area. Move the map and this list follows.</p><ol class="top" id="top"></ol></section>
<p class="mut">Drag to move, pinch or scroll to zoom, tap a dot or label to see that ski area.
The colour is snowfall from NOAA's National Blend of Models, run of <time class="upd" datetime="{cyc}">{esc(m['cycle'])}</time>, for the 24, 72 or 120 hours after that run, about 2.5 km across, so it smooths out single peaks.
Dots and labels are our own forecast for each ski area (today plus the next days), which also uses ECMWF and adjusts for the ski area's elevation, so the two can differ a little.
Faint stripes mark places outside NOAA's forecast area. Snow stations shows the snow depth measured this morning at USDA NRCS SNOTEL stations (public domain), with the change over the last 3 days. Not an avalanche forecast: check your local avalanche center before heading into the backcountry.
Map drawn with <a href="https://maplibre.org/">MapLibre GL JS</a> (BSD licence); labels in Noto Sans (SIL Open Font License). Lines, land and towns: Natural Earth (public domain).
Terrain: AWS Terrain Tiles, from USGS 3DEP, SRTM and GMTED2010 courtesy of the U.S. Geological Survey, ETOPO1 from NOAA, Canada's CDEM (contains information licensed under the Open Government Licence – Canada) and INEGI Continental relief 2016 (Mexico).</p>
<script src="vendor/maplibre/maplibre-gl.js?v={ver('vendor/maplibre/maplibre-gl.js')}"></script><script src="map.js?v={ver('map.js')}"></script><script>ppMap({json.dumps(cfg, separators=(',', ':'))})</script>'''
    title = 'Snow Map: Snowfall Forecast for US Ski Areas | Whiteroom'
    desc = 'Free map of forecast snowfall for the next 24 hours, 3 days and 5 days across the US, with shaded terrain and the ski areas getting the most snow. Updated several times a day from NOAA models.'
    head = f'<link rel="stylesheet" href="vendor/maplibre/maplibre-gl.css?v={ver("vendor/maplibre/maplibre-gl.css")}">'
    open(os.path.join(OUT, 'map.html'), 'w').write(shell(title, desc, 'map.html', body, depth=0, hero=hero, head=head, cls='mappage', active='map'))
    print('map page:', len(dots), 'ski areas')
    return True


def inch(x):
    return '0' if x < 0.5 else f'{x:.0f}' if x >= 1.5 or round(x) == x else f'{x:.1f}'


def clock(t):
    h = t.hour % 12 or 12
    return 'midnight' if t.hour == 0 and not t.minute else 'noon' if t.hour == 12 and not t.minute else f"{h} {'AM' if t.hour < 12 else 'PM'}"


def agree_line(rg, p):
    """One line under the big totals saying how much the models agree on the next 3 days, from the width of
    NOAA's NBM 10-90% range around our forecast (ranges.json). '' when there is no range or no real snow in it."""
    rows = (rg or {}).get('p', {}).get(p['id'])
    v = rows[0] if rows else None
    if not v:
        return ''
    lo, md, hi = (x / 10 for x in v)
    if hi < 2:
        return ''
    spread = (hi - lo) / max(md, 2.0)
    if spread < 1.2:
        cls, word = 'a1', 'Models agree'
    elif spread < 2.5:
        cls, word = 'a2', 'Models differ'
    else:
        cls, word = 'a3', 'Models disagree'
    return (f'<a class="agree {cls}" href="#range"><i aria-hidden="true"></i><span>Next 3 days: <b>{word}</b> · '
            f'{inch(lo)}–{inch(hi)}" range</span></a>')


def range_card(rg, p):
    """'How much could fall' card: low / likely / high for the 72-hour windows in ranges.json, or ''."""
    rows = (rg or {}).get('p', {}).get(p['id'])
    if not rows:
        return ''
    tz = ZoneInfo(p['tz'])
    when = lambda s: datetime.strptime(s, '%Y-%m-%dT%HZ').replace(tzinfo=timezone.utc).astimezone(tz)
    top = max([v[2] / 10 for v in rows if v] + [1.0])
    out = ''
    for win, v in zip(rg['windows'], rows):
        if not v:
            continue
        lo, md, hi = (x / 10 for x in v)
        a, b = when(win['start']), when(win['end'])
        label = f"{a:%a} {clock(a)} to {b:%a} {clock(b)}"
        if hi < 0.5:
            val = 'No snow expected'
        else:
            val = f'{inch(lo)}–{inch(hi)}" <small>likely {inch(md)}"</small>'
        pct = lambda x: round(100 * x / top, 1)
        out += (f'<div class="rr"><span class="rw">{label}</span><span class="rv">{val}</span>'
                f'<div class="rg" aria-hidden="true"><i style="left:{pct(lo)}%;width:{max(pct(hi) - pct(lo), 1)}%"></i><b style="left:{pct(md)}%"></b></div></div>')
    if not out:
        return ''
    return (f'<section class="card"><h2>How much could fall</h2><p class="lead">A low, likely and high total for the next few days.</p>{out}'
            '<p class="mut">There’s roughly a 1 in 10 chance of less snow than the low, and a 1 in 10 chance of more than the high. '
            'The spread comes from the range of outcomes in NOAA’s National Blend of Models; the likely number is our forecast. A narrow range means the models behind the blend agree; a wide one means they disagree. '
            'Times are local to this spot. Not an avalanche forecast.</p></section>')


def miles(a, b):
    """Great-circle distance in miles between two places."""
    la1, la2 = math.radians(a['la']), math.radians(b['la'])
    h = math.sin((la2 - la1) / 2) ** 2 + math.cos(la1) * math.cos(la2) * math.sin(math.radians(b['lo'] - a['lo']) / 2) ** 2
    return 3958.8 * 2 * math.asin(math.sqrt(h))


def season_chart(d, start):
    """Small SVG area chart of snow depth since the season start; '' if there's too little data."""
    pts = [(i, v) for i, v in enumerate(d) if v is not None]
    if len(pts) < 5 or max(v for _, v in pts) < 1:
        return ''
    W, H, L, B = 600, 120, 30, 18
    n = max(len(d) - 1, 1)
    top = max(12, math.ceil(max(v for _, v in pts) / 12) * 12)
    x = lambda i: L + (W - L - 4) * i / n
    y = lambda v: 6 + (H - B - 6) * (1 - v / top)
    line = ' '.join(f'{x(i):.1f},{y(v):.1f}' for i, v in pts)
    area = f'{x(pts[0][0]):.1f},{y(0):.1f} {line} {x(pts[-1][0]):.1f},{y(0):.1f}'
    grid = ''.join(f'<line class="gl" x1="{L}" x2="{W - 4}" y1="{y(t):.1f}" y2="{y(t):.1f}"/><text class="ax" x="{L - 4}" y="{y(t) + 4:.1f}" text-anchor="end">{t}"</text>' for t in (0, top // 2, top))
    s0 = date.fromisoformat(start)
    months = ''
    for k in range(0, 8):
        m = date(s0.year + (s0.month + k - 1) // 12, (s0.month + k - 1) % 12 + 1, 1)
        i = (m - s0).days
        if i > n:
            break
        months += f'<text class="ax" x="{x(i):.1f}" y="{H - 4}">{m:%b}</text>'
    return (f'<div class="sc"><svg viewBox="0 0 {W} {H}" role="img" aria-label="Snow depth since {s0:%B %-d}">{grid}'
            f'<polygon class="sca" points="{area}"/><polyline class="scl" points="{line}"/>{months}</svg></div>')


def snow_card(sn, stations, p, radius=25, most=3):
    """'Measured snow nearby': up to `most` SNOTEL stations within `radius` miles, or ''."""
    if not sn or not stations:
        return ''
    near = sorted((miles(p, q), q) for q in stations)
    near = [(m, q) for m, q in near if m <= radius][:most]
    if not near:
        return ''
    out, chart = '', ''
    for m, q in near:
        r = sn['s'][q['id']]
        d, w = r.get('d') or [], r.get('w') or []
        dn = d[-1] if d else None
        ch = lambda k: None if len(d) <= k or dn is None or d[-1 - k] is None else dn - d[-1 - k]
        gains = sum(max(0.0, b - a) for a, b in zip(d, d[1:]) if a is not None and b is not None)
        wn, wm = (w[-1] if w else None), r.get('wm')
        pct = f'{round(100 * wn / wm)}%' if wn is not None and (wm or 0) >= 1 else '–'   # tiny medians give silly percentages
        c72 = ch(3)
        fmt = lambda v: '–' if v is None else f'{v:+.0f}"' if v else '0"'
        when = date.fromisoformat(r['dt']).strftime('%b %-d') if r.get('dt') else ''
        out += (f'<div class="sn"><div class="snh"><b>{esc(q["n"])}</b><small>{q["e"]:,} ft · {m:.0f} mi away</small></div>'
                f'<div class="sng"><div><span>Snow depth</span><b>{"–" if dn is None else f"{dn:.0f}"}"</b></div>'
                f'<div><span>Change, 3 days</span><b>{fmt(c72)}</b></div>'
                f'<div><span>Depth gains since Oct 1</span><b>{gains:.0f}"</b></div>'
                f'<div><span>Water vs. normal</span><b>{pct}</b></div></div>')
        if not chart:
            chart = season_chart(d, sn['start'])
            out += chart
        out += '</div>'
    return (f'<section class="card"><h2>Measured snow nearby</h2><p class="lead">Readings from SNOTEL stations (USDA NRCS) as of midnight {when}.</p>{out}'
            '<p class="mut">Snow depth is measured at the station, which can differ from the slopes. Depth gains since Oct 1 add up the daily increases in depth, '
            'so they understate true snowfall as snow settles. Water vs. normal compares the snow\'s water content with the station\'s median for this date. '
            'Not an avalanche forecast.</p></section>')


def wx_day(wx, pid, d):
    """(high, low, wind, gust, snow level in 100s of ft, ratio) for one place and day, or None."""
    if not wx or pid not in wx['p'] or d not in wx['dates']:
        return None
    k = wx['dates'].index(d)
    return [col[k] for col in wx['p'][pid]]


def day_row(d, snow, w):
    dash = '–'
    hi, lo, wind, gust, sl, r = (w or [None] * 6)[:6]
    est = w[6] if w and len(w) > 6 else None   # our estimate from temperature, shown with ~ where the NBM has no ratio
    temp = dash if hi is None or lo is None else f'{hi}° / {lo}°'
    wtxt = dash if wind is None else f'{wind}' + (f' ({gust})' if gust is not None else '')
    return ('<tr><td>%s</td><td><span class="chip%s">%s</span></td><td>%s</td><td>%s</td><td>%s</td><td>%s</td></tr>' % (
        wk(d), heat(snow), dash if snow is None else '%.1f"' % snow, (dash if est is None else f'~{est}:1') if r is None else f'{r}:1', temp, wtxt,
        dash if sl is None else f"{sl * 100:,} ft"))


def by_state_all(resorts, st):
    return [(p, v) for p, v in resorts if p['st'] == st]


if __name__ == '__main__':
    main()
