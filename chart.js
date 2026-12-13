// Whiteroom hourly chart: the next ~3 days from hourly/<id>.json. Snow per hour coloured by powder quality, a running
// total, temperature with the freezing line, wind and gusts, day separators in the spot's own time, a "now" marker and
// tap or hover for each hour's numbers. Used by the home page cards and the resort pages. No libraries, no tracking.
(function () {
  const esc = s => String(s).replace(/[&<>"]/g, c => ({'&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;'}[c]));
  const fmt = {};
  function parts(d, tz) {
    const f = fmt[tz] || (fmt[tz] = new Intl.DateTimeFormat('en-US', {timeZone: tz, weekday: 'short', month: 'short', day: 'numeric', hour: 'numeric', hour12: false}));
    const o = {};
    for (const p of f.formatToParts(d)) o[p.type] = p.value;
    return {wd: o.weekday, mo: o.month, day: o.day, h: (+o.hour) % 24, key: o.month + o.day};
  }
  const hh = h => h === 0 ? 'Midnight' : h === 12 ? 'Noon' : h < 12 ? h + ' AM' : (h - 12) + ' PM';
  const short = h => h === 12 ? 'Noon' : h < 12 ? h + 'a' : (h - 12) + 'p';

  // Snow-to-liquid ratio from temperature (F) and wind (mph): the same curve as SLR and slr_curve() in build_forecast.py,
  // measured at Utah snow boards. Used only when the file has no ratio of its own ("r"); display only.
  const SLR = [[0, 13], [6, 14.2], [10, 14.3], [14, 14.2], [18, 13.3], [22, 12.3], [26, 11.5], [30, 10.3], [32, 8], [35, 0]];
  function slr(t, w) {
    if (t == null) return null;
    let r = SLR[SLR.length - 1][1];
    if (t <= SLR[0][0]) r = SLR[0][1];
    else for (let i = 1; i < SLR.length; i++) if (t <= SLR[i][0]) { const [a, ra] = SLR[i - 1], [b, rb] = SLR[i]; r = ra + (rb - ra) * (t - a) / (b - a); break; }
    return r * (1 - Math.min(.3, Math.max(0, ((w || 0) - 15) * .012)));
  }
  const qual = r => r == null ? ['wq0', 'not known'] : r >= 15 ? ['wq1', 'light and dry'] : r >= 10 ? ['wq2', 'medium'] : ['wq3', 'heavy and wet'];

  const CSS = `.wr{position:relative;margin:6px 0 2px;touch-action:pan-y}.wr svg{display:block;width:100%;height:auto;overflow:visible;-webkit-tap-highlight-color:transparent}
.wr:focus{outline:none}.wr:focus-visible{outline:2px solid var(--brand);outline-offset:3px;border-radius:6px}
.wr .ax{font:11px system-ui,sans-serif;fill:var(--mute)}.wr .dy{font:600 12px system-ui,sans-serif;fill:var(--ink)}.wr .dt{font:600 12px system-ui,sans-serif;fill:var(--brand)}
.wr .db{fill:var(--ink);opacity:.035}.wr .dl{stroke:var(--mute);opacity:.45}.wr .gl{stroke:var(--line)}
.wr .wq1{fill:#2563eb}.wr .wq2{fill:#8ab8f5}.wr .wq3{fill:#8e8a80}.wr .wq0{fill:#b9bdc6}
.wr .cum{fill:none;stroke:var(--ink);stroke-width:1.5;opacity:.75;stroke-linejoin:round}.wr .cl{font:600 11px system-ui,sans-serif;fill:var(--ink)}
.wr .tl{fill:none;stroke:#ea580c;stroke-width:2;stroke-linejoin:round;stroke-linecap:round}.wr .ta{fill:#ea580c;opacity:.08}
.wr .frz{stroke:#0e7490;stroke-dasharray:4 3;opacity:.8}.wr .fl{font:11px system-ui,sans-serif;fill:#0e7490}
.wr .wv{font:11px system-ui,sans-serif;fill:var(--mute)}.wr .wg1{fill:#b45309;font-weight:600}.wr .wg2{fill:#b91c1c;font-weight:700}
.wr .nw{stroke:var(--brand);stroke-width:1.5}.wr .nl{font:700 11px system-ui,sans-serif;fill:var(--brand)}.wr .past{opacity:.4}
.wr .hl{fill:var(--ink);opacity:.07}.wr .pn{font:600 11px system-ui,sans-serif;fill:var(--mute)}
.wr-tip{position:absolute;top:0;z-index:5;pointer-events:none;background:var(--card);color:var(--ink);border:1px solid var(--line);border-radius:10px;box-shadow:0 6px 20px rgba(0,0,0,.14);padding:8px 10px;font:12px/1.45 system-ui,sans-serif;min-width:150px;max-width:210px}
.wr-read{min-height:38px;margin:4px 0 0;padding:7px 10px;border-radius:8px;background:var(--h0);font:12.5px/1.45 system-ui,sans-serif;color:var(--ink)}.wr-read .m{color:var(--mute)}.wr-read i{display:inline-block;width:9px;height:9px;border-radius:2px;margin-right:5px}
.wr-tip b{font-size:13px}.wr-tip .m{color:var(--mute)}.wr-tip i{display:inline-block;width:9px;height:9px;border-radius:2px;margin-right:5px;vertical-align:0}
.wr-k{display:flex;gap:6px 14px;flex-wrap:wrap;font-size:12px;color:var(--mute);margin:8px 0 0}.wr-k b{color:var(--ink)}
.wr-k i{display:inline-block;width:11px;height:10px;border-radius:2px;margin-right:5px;vertical-align:-1px}
.wr-k .kc{height:2px;background:var(--ink);vertical-align:3px}.wr-k .kt{height:3px;background:#ea580c;vertical-align:3px}.wr-k .kf{height:0;border-top:2px dashed #0e7490;vertical-align:3px}
.wq1b{background:#2563eb}.wq2b{background:#8ab8f5}.wq3b{background:#8e8a80}.wq0b{background:#b9bdc6}
@media(prefers-color-scheme:dark){.wr .wq1,.wq1b{fill:#4f86ff;background:#4f86ff}.wr .wq2,.wq2b{fill:#a9c7f5;background:#a9c7f5}.wr .wq3,.wq3b{fill:#77716a;background:#77716a}.wr .wq0,.wq0b{fill:#4a4a52;background:#4a4a52}
.wr .tl{stroke:#fb923c}.wr .ta{fill:#fb923c}.wr-k .kt{background:#fb923c}.wr .frz{stroke:#22d3ee}.wr .fl{fill:#22d3ee}.wr-k .kf{border-top-color:#22d3ee}.wr .wg1{fill:#fbbf24}.wr .wg2{fill:#f87171}.wr .db{opacity:.05}.wr-tip{box-shadow:0 6px 20px rgba(0,0,0,.5)}}`;
  function style() {
    if (document.getElementById('wr-css')) return;
    const s = document.createElement('style'); s.id = 'wr-css'; s.textContent = CSS; document.head.appendChild(s);
  }

  // steps: [{at: start Date, h: hours, s: snow in, t, w, g, l, r}] from the file's variable-length steps
  function steps(x) {
    const out = [], t0 = new Date(x.t0).getTime(), hs = x.h || x.s.map(() => 1);
    let acc = 0, cum = 0;
    hs.forEach((h, i) => {
      const s = x.s[i] == null ? 0 : x.s[i] / 100, t = x.t[i], w = x.w[i];
      cum += s;
      const r = x.r && x.r[i] != null ? x.r[i] : slr(t, w);
      out.push({at: new Date(t0 + acc * 3600e3), h, s, cum, t, w, g: x.g ? x.g[i] : null, l: x.l ? x.l[i] : null, r});
      acc += h;
    });
    return out;
  }

  // The chart fills the room it has (cw px). Rows: day headers, snow bars with the running total, hour labels,
  // temperature, wind. Returns {html, cols}; cols map an x position (in viewBox units) to a step.
  function chart(x, st, cw) {
    const hours = st.reduce((a, b) => a + b.h, 0), W = Math.max(320, Math.round(cw)), wide = W > 640;
    const L = 38, R = 30, top = 34, PH = wide ? 170 : 120, gap = 22, TH = wide ? 74 : 58, WH = 20;
    const yS = top, yT = top + PH + gap, yW = yT + TH + 8, H = yW + WH + 4;
    const bw = (W - L - R) / hours;
    const rate = st.map(p => p.s / p.h), smax = Math.max(0.1, Math.ceil(Math.max(...rate) * 10) / 10);
    const cmax = Math.max(0.5, st[st.length - 1].cum);
    const temps = st.map(p => p.t).filter(v => v != null);
    const tlo = Math.floor((Math.min(...temps, 32) - 2) / 5) * 5, thi = Math.ceil((Math.max(...temps, 32) + 2) / 5) * 5;
    const ys = v => yS + PH - v / smax * PH, yc = v => yS + PH - v / cmax * PH * .92, yt = v => yT + TH - (v - tlo) / (thi - tlo) * TH;
    const every = bw * 3 >= 30 ? 3 : bw * 6 >= 30 ? 6 : 12, wEvery = bw * 6 >= 46 ? 6 : 12;
    let bg = '', g = '', fg = '';
    // axes
    for (let k = 0; k <= 2; k++) {
      const v = smax * k / 2, y = ys(v);
      g += `<line x1="${L}" x2="${W - R}" y1="${y}" y2="${y}" class="gl"/><text x="${L - 5}" y="${y + 4}" text-anchor="end" class="ax">${k ? (+v.toFixed(2)) + '"' : '0'}</text>`;
    }
    for (const v of [tlo, thi]) g += `<text x="${L - 5}" y="${yt(v) + 4}" text-anchor="end" class="ax">${v}°</text>`;
    if (32 > tlo && 32 < thi) g += `<line x1="${L}" x2="${W - R}" y1="${yt(32)}" y2="${yt(32)}" class="frz"/><text x="${W - R + 4}" y="${yt(32) + 4}" class="fl">32°</text>`;
    g += `<text x="${L - 5}" y="${yW + 13}" text-anchor="end" class="pn">mph</text>`;
    // days and hours
    const days = [], now = Date.now(), t0 = new Date(x.t0).getTime(), tEnd = t0 + hours * 3600e3;
    const nowX = now > t0 && now < tEnd ? L + (now - t0) / 3600e3 * bw : -999;
    let x0 = L;
    const cols = [];
    st.forEach((p, i) => {
      for (let k = 0; k < p.h; k++) {
        const q = parts(new Date(p.at.getTime() + k * 3600e3), x.tz), X = x0 + k * bw;
        if (!days.length || days[days.length - 1].key !== q.key) days.push({key: q.key, x: X, label: q.wd + ' ' + q.day, s: 0});
        if (q.h % every === 0 && q.h !== 0 && Math.abs(X - nowX) > 26) g += `<text x="${X}" y="${yS + PH + 15}" text-anchor="middle" class="ax">${short(q.h)}</text>`;
        if (q.h % wEvery === 0 && q.h !== 0 || (i === 0 && k === 0)) {
          // wind at this hour: the step's wind, gusts after a slash; amber from 30 mph gusts, red from 45
          if (p.w != null && X > L + 6 && X < W - R - 8) {
            const c = p.g >= 45 ? ' wg2' : p.g >= 30 ? ' wg1' : '';
            fg += `<text x="${X}" y="${yW + 13}" text-anchor="middle" class="wv${c}">${p.w}${p.g != null ? '/' + p.g : ''}</text>`;
          }
        }
      }
      days[days.length - 1].s += p.s;
      cols.push({x0, x1: x0 + p.h * bw, i});
      x0 += p.h * bw;
    });
    days.forEach((d, j) => {
      const xe = j + 1 < days.length ? days[j + 1].x : W - R;
      if (j % 2 === 0) bg += `<rect x="${d.x}" y="${yS - 30}" width="${xe - d.x}" height="${yW + WH - yS + 30}" class="db"/>`;
      if (j) bg += `<line x1="${d.x}" x2="${d.x}" y1="${yS - 30}" y2="${yW + WH}" class="dl"/>`;
      const room = xe - d.x;
      if (room >= 44) {
        const tot = d.s >= 0.05 ? d.s.toFixed(1) + '"' : '0"';
        g += `<text x="${d.x + 5}" y="${yS - 16}" class="dy">${esc(d.label)}</text>`;
        if (room >= 44) g += `<text x="${d.x + 5}" y="${yS - 3}" class="dt">${tot}</text>`;
      }
    });
    // bars (dimmed before now), running total, temperature
    let cum = `M${L} ${yc(0)}`, tl = '', ta = '', lastX = L;
    st.forEach((p, i) => {
      const c = cols[i], w = c.x1 - c.x0, past = p.at.getTime() + p.h * 3600e3 <= now ? ' past' : '';
      if (p.s > 0.004) {
        const y = ys(rate[i]), pad = Math.min(1, w * .15);
        g += `<rect x="${(c.x0 + pad).toFixed(1)}" y="${y.toFixed(1)}" width="${(w - 2 * pad).toFixed(1)}" height="${Math.max(1, yS + PH - y).toFixed(1)}" rx="${Math.min(2, w / 4).toFixed(1)}" class="${qual(p.s > 0 ? p.r : null)[0]}${past}"/>`;
      }
      cum += `L${c.x1.toFixed(1)} ${yc(p.cum).toFixed(1)}`;
      if (p.t != null) { const X = ((c.x0 + c.x1) / 2).toFixed(1), Y = yt(p.t).toFixed(1); tl += (tl ? 'L' : 'M') + X + ' ' + Y; ta += (ta ? 'L' : 'M' + X + ' ' + (yT + TH) + 'L') + X + ' ' + Y; lastX = X; }
    });
    g += `<path d="${cum}" class="cum"/>`;
    const tot = st[st.length - 1].cum;
    if (tot >= 0.05) g += `<text x="${W - R + 4}" y="${yc(tot) + 4}" class="cl">${tot.toFixed(1)}"</text>`;
    if (ta) g += `<path d="${ta}L${lastX} ${yT + TH}Z" class="ta"/><path d="${tl}" class="tl"/>`;
    if (nowX > 0) {
      const nx = nowX;
      fg += `<line x1="${nx.toFixed(1)}" x2="${nx.toFixed(1)}" y1="${yS - 2}" y2="${yW + WH}" class="nw"/><text x="${nx.toFixed(1)}" y="${yS + PH + 15}" text-anchor="middle" class="nl" style="paint-order:stroke;stroke:var(--card);stroke-width:4px">Now</text>`;
    }
    const html = `<svg viewBox="0 0 ${W} ${H}" role="img" aria-label="Snow, running total, temperature and wind, hour by hour for the next ${Math.round(hours / 24)} days">${bg}${g}${fg}<rect class="hl" x="0" y="${yS - 30}" width="0" height="${yW + WH - yS + 30}"/></svg>`;
    return {html, cols, W, H, top: yS - 30};
  }

  function tip(x, p) {
    const s0 = parts(p.at, x.tz), s1 = parts(new Date(p.at.getTime() + p.h * 3600e3), x.tz);
    const [qc, qn] = qual(p.s > 0.004 ? p.r : null);
    let h = `<b>${esc(s0.wd)} ${hh(s0.h)}${p.h > 1 ? '–' + hh(s1.h) : ''}</b><br>`;
    h += p.s > 0.004 ? `<i class="${qc}b"></i>${p.s.toFixed(2)}" snow, ${qn}<br>` : `<span class="m">No snow</span><br>`;
    h += `<span class="m">Running total</span> ${p.cum.toFixed(1)}"<br>`;
    if (p.t != null) h += `<span class="m">Temp</span> ${p.t}°F<br>`;
    if (p.w != null) h += `<span class="m">Wind</span> ${p.w} mph${p.g != null ? `, gusts ${p.g}` : ''}<br>`;
    if (p.s > 0.004 && p.l != null) h += `<span class="m">Snow level</span> ${(p.l * 100).toLocaleString()} ft`;
    return h;
  }

  function line(x, p) {
    const s0 = parts(p.at, x.tz), s1 = parts(new Date(p.at.getTime() + p.h * 3600e3), x.tz);
    const [qc, qn] = qual(p.s > 0.004 ? p.r : null);
    const bits = [`<b>${esc(s0.wd)} ${hh(s0.h)}${p.h > 1 ? '–' + hh(s1.h) : ''}</b>`,
      p.s > 0.004 ? `<i class="${qc}b"></i>${p.s.toFixed(2)}" ${qn}` : 'no snow', `total ${p.cum.toFixed(1)}"`];
    if (p.t != null) bits.push(p.t + '°F');
    if (p.w != null) bits.push(`wind ${p.w}${p.g != null ? ', gusts ' + p.g : ''} mph`);
    if (p.s > 0.004 && p.l != null) bits.push(`snow level ${(p.l * 100).toLocaleString()} ft`);
    return bits.join(' <span class="m">·</span> ');
  }
  const HINT = '<span class="m">Hover over or tap the chart to see each hour’s numbers.</span>';

  function table(x, st) {
    // 3-hour rows: hourly steps are grouped in threes, 3-hour steps stand alone
    const bins = [];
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

  function draw(box, x, st) {
    const c = chart(x, st, box.clientWidth || 340);
    const narrow = (box.clientWidth || 340) < 560;
    box.innerHTML = c.html + '<div class="wr-tip" hidden></div>' + (narrow ? `<div class="wr-read" aria-live="polite">${HINT}</div>` : '');
    const svg = box.firstChild, tp = box.querySelector('.wr-tip'), rd = box.querySelector('.wr-read'), hl = svg.querySelector('.hl');
    let cur = -1;
    const show = i => {
      if (i < 0 || i >= c.cols.length) return;
      cur = i;
      const col = c.cols[i], sc = box.clientWidth / c.W;
      hl.setAttribute('x', col.x0); hl.setAttribute('width', col.x1 - col.x0);
      if (rd) { rd.innerHTML = line(x, st[i]); return; }
      tp.innerHTML = tip(x, st[i]); tp.hidden = false;
      const mid = (col.x0 + col.x1) / 2 * sc, tw = tp.offsetWidth;
      tp.style.top = Math.round((c.top + 44) * sc) + 'px';
      tp.style.left = Math.round(mid > box.clientWidth / 2 ? Math.max(0, mid - tw - 12) : Math.min(box.clientWidth - tw, mid + 12)) + 'px';
    };
    const hide = () => { cur = -1; tp.hidden = true; hl.setAttribute('width', 0); if (rd) rd.innerHTML = HINT; };
    const at = e => {
      const r = svg.getBoundingClientRect(), X = (e.clientX - r.left) / r.width * c.W;
      return c.cols.findIndex(k => X >= k.x0 && X < k.x1);
    };
    svg.addEventListener('pointermove', e => { if (e.pointerType === 'mouse') show(at(e)); });
    svg.addEventListener('pointerleave', e => { if (e.pointerType === 'mouse') hide(); });
    svg.addEventListener('click', e => { const i = at(e); i === cur && e.pointerType !== 'mouse' ? hide() : show(i); });
    box.onkeydown = e => {
      if (e.key === 'ArrowRight' || e.key === 'ArrowLeft') { e.preventDefault(); show(cur < 0 ? 0 : Math.max(0, Math.min(c.cols.length - 1, cur + (e.key === 'ArrowRight' ? 1 : -1)))); }
      else if (e.key === 'Escape') hide();
    };
    box.onblur = hide;
  }

  // el: container; url: hourly/<id>.json. Fills el with the chart, a key and a 3-hour table.
  window.ppHourly = function (el, url) {
    style();
    return fetch(url, {cache: 'no-cache'}).then(r => { if (!r.ok) throw 0; return r.json(); }).then(x => {
      if (!x.s || !x.s.length) throw 0;
      const st = steps(x), tot = st[st.length - 1].cum, three = st.find(p => p.h > 1);
      const q3 = three ? parts(three.at, x.tz) : null;
      el.innerHTML = `<p class="wr-k"><span><b>${tot.toFixed(1)}"</b> in the next ${Math.round(st.reduce((a, b) => a + b.h, 0) / 24)} days</span><span><i class="wq2b"></i><i class="wq3b"></i>Snow per hour, by quality</span><span><i class="kc"></i>Running total</span><span><i class="kt"></i>Temperature</span><span><i class="kf"></i>Freezing</span></p>
<div class="wr" tabindex="0" aria-label="Hourly chart. Use the arrow keys to read each hour."></div>
<p><small>Hover over or tap the chart for each hour. Colours are powder quality, our estimate from temperature and wind (dark blue light and dry, pale blue medium, grey heavy and wet); it rarely calls snow light and dry. Wind row: mph/gusts, amber from 30 mph gusts, red from 45.${q3 ? ` From ${esc(q3.wd)} ${hh(q3.h)} the bars are 3 hours wide, because the model's steps get longer; their height is still snow per hour.` : ''}</small></p>
<details><summary>3-hour table</summary>${table(x, st)}<p><small>Wind is mph, gusts in brackets. Snow level shows when snow is falling.</small></p></details>
<p><small>Timing comes from the National Blend of Models (hourly for 2 days, then every 3 hours); amounts match the daily totals. Times are local to this spot.</small></p>`;
      const box = el.querySelector('.wr');
      draw(box, x, st);
      let w = box.clientWidth, t;
      new ResizeObserver(() => { if (Math.abs(box.clientWidth - w) < 8) return; w = box.clientWidth; clearTimeout(t); t = setTimeout(() => draw(box, x, st), 120); }).observe(box);
    }).catch(() => { el.innerHTML = '<p><small>An hourly forecast isn’t available for this spot (the National Blend of Models doesn’t cover it).</small></p>'; });
  };
})();
