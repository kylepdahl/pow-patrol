// Whiteroom hourly chart: snow bars + temperature line for the next ~3 days, from hourly/<id>.json.
// Used by the home page cards and the resort pages. No libraries, no tracking.
(function () {
  const esc = s => String(s).replace(/[&<>"]/g, c => ({'&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;'}[c]));
  function parts(d, tz) {
    const f = new Intl.DateTimeFormat('en-US', {timeZone: tz, weekday: 'short', month: 'short', day: 'numeric', hour: 'numeric', hour12: false});
    const o = {};
    for (const p of f.formatToParts(d)) o[p.type] = p.value;
    return {wd: o.weekday, mo: o.month, day: o.day, h: (+o.hour) % 24};
  }
  const hh = h => h === 0 ? 'Midnight' : h === 12 ? 'Noon' : h < 12 ? h + ' AM' : (h - 12) + ' PM';
  const short = h => h === 0 ? '12a' : h === 12 ? 'Noon' : h < 12 ? h + 'a' : (h - 12) + 'p';

  // steps: [{at: start Date, h: hours, s: snow in, t, w, g, l}] from the file's variable-length steps
  function steps(x) {
    const out = [], t0 = new Date(x.t0).getTime(), hs = x.h || x.s.map(() => 1);
    let acc = 0;
    hs.forEach((h, i) => { out.push({at: new Date(t0 + acc * 3600e3), h, s: x.s[i] == null ? 0 : x.s[i] / 100, t: x.t[i], w: x.w[i], g: x.g[i], l: x.l[i]}); acc += h; });
    return out;
  }

  // cw: the room the chart has; on wide screens the hours stretch to fill it, on phones it scrolls sideways
  function svg(x, cw) {
    const st = steps(x), hours = st.reduce((a, b) => a + b.h, 0), L = 40, R = 40, T = 26, B = 26, PH = cw > 700 ? 190 : 150;
    const bw = Math.max(9, Math.floor((cw - L - R) / hours * 10) / 10 || 9);
    const W = L + R + hours * bw, H = T + PH + B;
    const rate = st.map(p => p.s / p.h);                      // inches per hour, so 3-hour steps compare fairly
    const smax = Math.max(0.25, Math.ceil(Math.max(...rate) * 8) / 8);
    const temps = st.map(p => p.t).filter(v => v != null);
    let tlo = Math.floor((Math.min(...temps) - 3) / 5) * 5, thi = Math.ceil((Math.max(...temps) + 3) / 5) * 5;
    const ys = v => T + PH - v / smax * PH, yt = v => T + PH - (v - tlo) / (thi - tlo) * PH;
    let g = '';
    for (let k = 0; k <= 2; k++) {
      const v = smax * k / 2, y = ys(v);
      g += `<line x1="${L}" x2="${W - R}" y1="${y}" y2="${y}" class="gl"/><text x="${L - 6}" y="${y + 4}" text-anchor="end" class="ax">${k ? (+v.toFixed(2)) + '"' : '0'}</text>`;
    }
    for (let k = 0; k <= 2; k++) {
      const v = Math.round(tlo + (thi - tlo) * k / 2);
      g += `<text x="${W - R + 6}" y="${yt(v) + 4}" class="ax tt">${v}°</text>`;
    }
    if (32 > tlo && 32 < thi) g += `<line x1="${L}" x2="${W - R}" y1="${yt(32)}" y2="${yt(32)}" class="frz"/>`;
    let x0 = L, d = '', prev = null;
    st.forEach((p, i) => {
      const w = p.h * bw;
      // day boundaries and hour ticks for every hour this step covers
      for (let k = 0; k < p.h; k++) {
        const q = parts(new Date(p.at.getTime() + k * 3600e3), x.tz), X = x0 + k * bw;
        if (q.h === 0) g += `<line x1="${X}" x2="${X}" y1="${T - 18}" y2="${T + PH}" class="dl"/>`;
        if ((q.h === 0 && X < W - R - 60) || (i === 0 && k === 0 && q.h <= 12)) g += `<text x="${X + 4}" y="${T - 8}" class="dy">${esc(q.wd + ' ' + q.mo + ' ' + q.day)}</text>`;
        if (q.h % 6 === 0) g += `<text x="${X}" y="${T + PH + 16}" text-anchor="middle" class="ax">${short(q.h)}</text>`;
      }
      const s0 = parts(p.at, x.tz), s1 = parts(new Date(p.at.getTime() + p.h * 3600e3), x.tz);
      const tip = `${s0.wd} ${hh(s0.h)}${p.h > 1 ? '–' + hh(s1.h) : ''}: ${p.s.toFixed(2)}" snow` + (p.t != null ? `, ${p.t}°F` : '') + (p.w != null ? `, wind ${p.w} mph` : '') + (p.g != null ? ` (gusts ${p.g})` : '');
      const y = ys(rate[i]);
      if (p.s > 0) g += `<rect x="${x0 + 1}" y="${y}" width="${w - 2}" height="${Math.max(1, T + PH - y)}" rx="2" class="sb"/>`;
      g += `<rect x="${x0}" y="${T}" width="${w}" height="${PH}" fill="transparent"><title>${esc(tip)}</title></rect>`;
      if (p.t != null) { d += (prev != null ? 'L' : 'M') + (x0 + w) + ' ' + yt(p.t); }
      prev = p.t; x0 += w;
    });
    g += `<path d="${d}" class="tl"/>`;
    return `<svg viewBox="0 0 ${W} ${H}" width="${W}" height="${H}" role="img" aria-label="Snow and temperature for the next ${Math.round(hours / 24)} days">${g}</svg>`;
  }

  function table(x) {
    // 3-hour rows: hourly steps are grouped in threes, 3-hour steps stand alone
    const st = steps(x), bins = [];
    for (const p of st) {
      const b = bins[bins.length - 1];
      if (b && b.hrs < 3 && p.h === 1) { b.hrs += 1; b.items.push(p); } else bins.push({at: p.at, hrs: p.h, items: [p]});
    }
    let rows = '', last = '';
    for (const b of bins) {
      const q = parts(b.at, x.tz), day = q.wd + ' ' + q.mo + ' ' + q.day, it = b.items;
      const s = it.reduce((a, p) => a + p.s, 0), t = it.map(p => p.t).filter(v => v != null), w = it.map(p => p.w).filter(v => v != null);
      const gu = it.map(p => p.g).filter(v => v != null), lv = it.map(p => p.l).filter(v => v != null);
      if (day !== last) { rows += `<tr class="dr"><th colspan="5">${esc(day)}</th></tr>`; last = day; }
      rows += `<tr><td>${hh(q.h)}</td><td class="sv">${s >= 0.05 ? s.toFixed(1) + '"' : '–'}</td><td>${t.length ? Math.round(t.reduce((a, c) => a + c) / t.length) + '°' : '–'}</td><td>${w.length ? Math.max(...w) + (gu.length ? ' (' + Math.max(...gu) + ')' : '') : '–'}</td><td>${s >= 0.05 && lv.length ? (Math.min(...lv) * 100).toLocaleString() + ' ft' : '–'}</td></tr>`;
    }
    return `<div class="tablewrap"><table class="ht"><tr><th>Starting</th><th>Snow</th><th>Temp</th><th>Wind</th><th>Snow level</th></tr>${rows}</table></div>`;
  }

  // el: container; url: hourly/<id>.json. Fills el with the chart, a key and a 3-hour table.
  window.ppHourly = function (el, url) {
    return fetch(url, {cache: 'no-cache'}).then(r => { if (!r.ok) throw 0; return r.json(); }).then(x => {
      if (!x.s || !x.s.length) throw 0;
      const tot = x.s.reduce((a, b) => a + (b || 0), 0) / 100;
      el.innerHTML = `<p class="hk"><span><i class="ks"></i>Snow (inches per hour)</span><span><i class="kt"></i>Temperature (°F, right scale)</span><span><b>${tot.toFixed(1)}"</b> total</span></p>
<div class="hc">${svg(x, el.clientWidth)}</div>
<details><summary>3-hour table</summary>${table(x)}<p><small>Wind is mph, gusts in brackets. Snow level shows when snow is falling.</small></p></details>
<p><small>Timing comes from the National Blend of Models (hourly for 2 days, then every 3 hours); amounts match the daily totals. Times are local to this spot.</small></p>`;
    }).catch(() => { el.innerHTML = '<p><small>An hourly forecast isn’t available for this spot (the National Blend of Models doesn’t cover it).</small></p>'; });
  };
})();
