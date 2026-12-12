// Pow Patrol snow map. Plain SVG, no map library or tile server: the page carries the outlines, the terrain and
// snowfall are pictures on NOAA's NBM grid, and everything here is drawn in that grid's units (cells / 3).
// Data comes from the page: ppMap({d: ski areas, c: towns, r: regions, w, h, win, rel: [light, dark]}).
function ppMap(M) {
  const svg = document.getElementById('map'), box = document.getElementById('mb');
  const $ = id => document.getElementById(id);
  const NS = 'http://www.w3.org/2000/svg';
  const el = (t, a) => { const e = document.createElementNS(NS, t); for (const k in a) e.setAttribute(k, a[k]); return e; };
  const esc = s => String(s).replace(/[&<>"]/g, c => ({'&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;'}[c]));
  const W = M.w, H = M.h, WK = [24, 72, 120], COL = {24: 5, 72: 6, 120: 7};
  let win = 120, v = {cx: 0, cy: 0, w: W}, sel = null, moved = false;

  // colour for an amount, from the same stops as the pictures
  const stops = M.stops;
  function color(x) {
    if (x < stops[0][0]) return null;
    let c = stops[0][1];
    for (const [s, h] of stops) if (x >= s) c = h;
    return c;
  }
  const dark = c => { const n = parseInt(c.slice(1), 16); return (0.299 * (n >> 16) + 0.587 * (n >> 8 & 255) + 0.114 * (n & 255)) < 150; };

  // terrain picture that matches the visitor's light/dark setting
  const mq = matchMedia('(prefers-color-scheme: dark)');
  const rel = $('rel'), setRel = () => rel.setAttribute('href', mq.matches ? M.rel[1] : M.rel[0]);
  setRel(); mq.addEventListener && mq.addEventListener('change', setRel);

  const snow = $('snowimg');
  function setWin(k) {
    win = k;
    snow.setAttribute('href', M.win[k]);
    document.querySelectorAll('#wins button').forEach(b => b.setAttribute('aria-pressed', +b.dataset.w === k));
    $('lgt').textContent = {24: 'Next 24 hours', 72: 'Next 3 days', 120: 'Next 5 days'}[k];
    draw(true);
    if (sel) show(sel);
  }

  // ---- view: centre + width in map units; height follows the box's shape
  const aspect = () => box.clientHeight / Math.max(1, box.clientWidth);
  function clamp() {
    v.w = Math.min(Math.max(v.w, 28), W * 1.15);
    const h = v.w * aspect();
    v.cx = Math.min(Math.max(v.cx, 0), W);
    v.cy = Math.min(Math.max(v.cy, 0), H);
    return h;
  }
  function apply() {
    const h = clamp();
    svg.setAttribute('viewBox', `${(v.cx - v.w / 2).toFixed(2)} ${(v.cy - h / 2).toFixed(2)} ${v.w.toFixed(2)} ${h.toFixed(2)}`);
    draw(false);
  }
  function fit(b) {   // b = [x, y, w, h]
    const a = aspect();
    v.cx = b[0] + b[2] / 2; v.cy = b[1] + b[3] / 2;
    v.w = Math.max(b[2], b[3] / a);
    apply();
  }
  const upp = () => v.w / Math.max(1, box.clientWidth);   // map units per screen pixel

  // ---- drawing: dots, towns, labels, all sized in screen pixels
  const gDots = $('dots'), gTown = $('towns'), gLab = $('labs'), ring = $('sel');
  const dots = M.d.map(d => {
    const c = el('circle', {cx: d[3], cy: d[4]});
    gDots.appendChild(c);
    return c;
  });
  let listTimer = 0;
  function draw(full) {
    const u = upp(), h = v.w * aspect(), x0 = v.cx - v.w / 2, y0 = v.cy - h / 2;
    const inView = d => d[3] >= x0 && d[3] <= x0 + v.w && d[4] >= y0 && d[4] <= y0 + h;
    const k = COL[win];
    if (full || draw.u !== u) {
      M.d.forEach((d, i) => {
        const c = color(d[k]), e = dots[i];
        e.setAttribute('r', ((c ? 3.6 : 2.4) * u).toFixed(3));
        e.setAttribute('class', c ? 'dot' : 'dz');
        if (c) e.setAttribute('fill', c); else e.removeAttribute('fill');
      });
      draw.u = u;
    }
    ring.setAttribute('r', sel ? (9 * u).toFixed(3) : 0);
    // labels: biggest totals in view first, then towns, skipping anything that would overlap
    gLab.textContent = ''; gTown.textContent = '';
    const taken = [];
    const free = (x, y, w, hh) => {
      for (const t of taken) if (x < t[0] + t[2] && t[0] < x + w && y < t[1] + t[3] && t[1] < y + hh) return false;
      taken.push([x, y, w, hh]); return true;
    };
    const fs = 12 * u, pad = 5 * u, maxLab = Math.max(4, Math.round(box.clientWidth / 75));
    const top = M.d.filter(d => inView(d) && d[k] >= 1).sort((a, b) => b[k] - a[k]);
    let n = 0;
    for (const d of top) {
      if (n >= maxLab) break;
      const txt = `${d[1]} ${d[k]}″`, th = 20 * u;
      const t = el('text', {'font-size': fs, 'font-weight': 700, dy: '.35em'});
      t.textContent = txt;
      gLab.appendChild(t);
      const tw = (t.getComputedTextLength() || txt.length * 7.4 * u) + 12 * u;   // real text width, so long names fit their pill
      gLab.removeChild(t);
      let lx = d[3] + 6 * u, ly = d[4] - th - 4 * u;
      if (lx + tw > x0 + v.w - 50 * u) lx = d[3] - 6 * u - tw;   // flip to the left near the right edge (and the zoom buttons)
      if (ly < y0) ly = d[4] + 4 * u;
      if (!free(lx, ly, tw, th) && !free(lx = d[3] - 6 * u - tw, ly, tw, th)) continue;
      const c = color(d[k]), g = el('g', {class: 'lab', 'data-i': M.d.indexOf(d)});
      g.appendChild(el('rect', {x: lx, y: ly, width: tw, height: th, rx: 10 * u, fill: c}));
      t.setAttribute('x', lx + 6 * u); t.setAttribute('y', ly + th / 2); t.setAttribute('fill', dark(c) ? '#fff' : '#0c1a33');
      g.appendChild(t); gLab.appendChild(g); n++;
    }
    const zoomed = v.w < 260;
    for (const c of M.c) {
      if (c[3] === 2 && !zoomed) continue;
      if (c[1] < x0 || c[1] > x0 + v.w || c[2] < y0 || c[2] > y0 + h) continue;
      const tw = (c[0].length * 6.2 + 8) * u, th = 14 * u;
      if (!free(c[1] + 4 * u, c[2] - th / 2, tw, th)) continue;
      gTown.appendChild(el('circle', {cx: c[1], cy: c[2], r: 2 * u}));
      const t = el('text', {x: c[1] + 5 * u, y: c[2], dy: '.35em', 'font-size': (c[3] === 1 ? 11.5 : 10.5) * u, 'stroke-width': 3 * u});
      t.textContent = c[0];
      gTown.appendChild(t);
    }
    clearTimeout(listTimer);
    if (!list.done) { list.done = 1; list(top); } else listTimer = setTimeout(() => list(top), 120);
  }

  function list(top) {
    const k = COL[win];
    const heat = x => x < 1 ? '' : x < 4 ? ' h1' : x < 8 ? ' h2' : x < 12 ? ' h3' : x < 18 ? ' h4' : ' h5';
    const t = top.slice(0, 10);
    $('top').innerHTML = t.map(d => `<li><a href="snow/${d[0]}.html">${esc(d[1])}<small>${esc(M.s[d[2]] || d[2])}</small></a><span class="chip${heat(d[k] / (win / 48))}">${d[k]}″</span></li>`).join('')
      || '<li class="mut">No snow of an inch or more forecast in this view.</li>';
    $('toph').textContent = `Most snow in this view, ${$('lgt').textContent.toLowerCase()}`;
  }

  function show(d) {
    sel = d;
    if (!d) { ring.setAttribute('r', 0); $('pick').hidden = true; return; }
    ring.setAttribute('cx', d[3]); ring.setAttribute('cy', d[4]); ring.setAttribute('r', 9 * upp());
    const p = $('pick');
    p.hidden = false;
    p.innerHTML = `<div><b>${esc(d[1])}</b><small>${esc(M.s[d[2]] || d[2])}</small></div>
<div class="pv"><span><i>1 day</i>${d[5]}″</span><span><i>3 days</i>${d[6]}″</span><span><i>5 days</i>${d[7]}″</span></div>
<a class="go" href="snow/${d[0]}.html">Full forecast</a>`;
  }

  // ---- pan, zoom, tap
  const pts = new Map();
  let start = null;
  const toMap = (x, y) => {
    const r = box.getBoundingClientRect(), u = upp(), h = v.w * aspect();
    return [v.cx - v.w / 2 + (x - r.left) * u, v.cy - h / 2 + (y - r.top) * u];
  };
  function zoomAt(f, x, y) {
    const [mx, my] = toMap(x, y), ow = v.w;
    v.w = Math.min(Math.max(v.w * f, 28), W * 1.15);
    const s = v.w / ow;
    v.cx = mx - (mx - v.cx) * s; v.cy = my - (my - v.cy) * s;
    apply();
  }
  box.addEventListener('pointerdown', e => {
    if (e.target.closest('button')) return;
    box.setPointerCapture(e.pointerId);
    pts.set(e.pointerId, [e.clientX, e.clientY]);
    moved = false;
    start = {v: {...v}, pts: new Map(pts)};
  });
  box.addEventListener('pointermove', e => {
    if (!pts.has(e.pointerId)) return;
    pts.set(e.pointerId, [e.clientX, e.clientY]);
    const a = [...start.pts.values()], b = [...pts.values()];
    if (a.length === 1 && b.length === 1) {
      const dx = b[0][0] - a[0][0], dy = b[0][1] - a[0][1];
      if (Math.abs(dx) + Math.abs(dy) > 6) moved = true;
      if (!moved) return;
      const u = start.v.w / box.clientWidth;
      v.cx = start.v.cx - dx * u; v.cy = start.v.cy - dy * u; v.w = start.v.w;
      apply();
    } else if (a.length >= 2 && b.length >= 2) {
      moved = true;
      const d0 = Math.hypot(a[0][0] - a[1][0], a[0][1] - a[1][1]), d1 = Math.hypot(b[0][0] - b[1][0], b[0][1] - b[1][1]);
      const r = box.getBoundingClientRect(), u0 = start.v.w / box.clientWidth, h0 = start.v.w * aspect();
      const m0 = [(a[0][0] + a[1][0]) / 2 - r.left, (a[0][1] + a[1][1]) / 2 - r.top];
      const m1 = [(b[0][0] + b[1][0]) / 2 - r.left, (b[0][1] + b[1][1]) / 2 - r.top];
      const mx = start.v.cx - start.v.w / 2 + m0[0] * u0, my = start.v.cy - h0 / 2 + m0[1] * u0;
      v.w = Math.min(Math.max(start.v.w * d0 / Math.max(d1, 1), 28), W * 1.15);
      const u1 = v.w / box.clientWidth, h1 = v.w * aspect();
      v.cx = mx - m1[0] * u1 + v.w / 2; v.cy = my - m1[1] * u1 + h1 / 2;
      apply();
    }
  });
  const end = e => {
    if (!pts.has(e.pointerId)) return;
    pts.delete(e.pointerId);
    if (!moved && pts.size === 0 && e.type === 'pointerup') tap(e.clientX, e.clientY);
    start = {v: {...v}, pts: new Map(pts)};
  };
  box.addEventListener('pointerup', end);
  box.addEventListener('pointercancel', end);
  box.addEventListener('wheel', e => { e.preventDefault(); zoomAt(Math.exp(e.deltaY * 0.0015), e.clientX, e.clientY); }, {passive: false});
  box.addEventListener('dblclick', e => { if (e.target.closest('button')) return; e.preventDefault(); zoomAt(0.5, e.clientX, e.clientY); });
  function tap(x, y) {
    const lab = document.elementFromPoint(x, y);
    const g = lab && lab.closest && lab.closest('.lab');
    if (g) return show(M.d[+g.dataset.i]);
    const [mx, my] = toMap(x, y), u = upp();
    let best = null, bd = (26 * u) ** 2;
    for (const d of M.d) { const k = (d[3] - mx) ** 2 + (d[4] - my) ** 2; if (k < bd) { bd = k; best = d; } }
    show(best);
  }
  const mid = f => { const r = box.getBoundingClientRect(); zoomAt(f, r.left + r.width / 2, r.top + r.height / 2); };
  $('zin').onclick = () => mid(0.5);
  $('zout').onclick = () => mid(2);

  // ---- regions, windows, resize, deep link
  document.querySelectorAll('#regs button').forEach(b => b.onclick = () => {
    document.querySelectorAll('#regs button').forEach(x => x.setAttribute('aria-pressed', x === b));
    fit(M.r[+b.dataset.r][1]);
    box.scrollIntoView({block: 'nearest', behavior: 'smooth'});
  });
  document.querySelectorAll('#wins button').forEach(b => b.onclick = () => setWin(+b.dataset.w));
  let rt = 0;
  addEventListener('resize', () => { clearTimeout(rt); rt = setTimeout(apply, 100); });
  addEventListener('hashchange', () => {   // a ski area link while the map is already open
    const d = M.d.find(x => x[0] === decodeURIComponent(location.hash.slice(1)));
    if (d) { v = {cx: d[3], cy: d[4], w: 140}; apply(); show(d); box.scrollIntoView({block: 'nearest'}); }
  });
  const want = decodeURIComponent(location.hash.slice(1)), hit = M.d.find(d => d[0] === want);
  if (hit) { v = {cx: hit[3], cy: hit[4], w: 140}; apply(); show(hit); }
  else fit(M.r[0][1]);
  setWin(120);
  Object.values(M.win).forEach(f => { new Image().src = f; });   // warm the other two pictures so the toggle is instant
}
