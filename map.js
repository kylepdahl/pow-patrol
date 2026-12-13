// Whiteroom snow map (map.html), drawn with MapLibre GL JS (vendor/maplibre, BSD-3-Clause licence, see
// vendor/maplibre/LICENSE.txt). Everything it loads comes from this site: no outside map tiles, fonts or scripts.
//   Terrain shading: tiles/hs and, for the West at zoom 8, tiles/hs8 (tools/make_hillshade_tiles.py, from AWS Terrain Tiles: USGS 3DEP/SRTM/GMTED2010, NOAA ETOPO1,
//                    Canada CDEM under the Open Government Licence – Canada, INEGI Continental relief 2016).
//   Land, lines, towns: map_geo.json (tools/make_map_geo.py, Natural Earth, public domain).
//   Label font: fonts/ (Noto Sans, SIL Open Font License 1.1, see fonts/OFL.txt).
//   Snow colours: snowmap-*-bands.json (and snowmap-ak-*-bands.json for Alaska), sharp contour bands (or snowmap-*.webp where those are missing and for browsers
//                 without WebGL) from build_forecast.py, NOAA National Blend of Models snowfall, public domain.
//   Ski area dots: our own forecast; locations from OpenStreetMap (ODbL), credited in the footer.
//   Snow stations (optional layer): measured depth at USDA NRCS SNOTEL stations (public domain), stations.json from build_pages.py.
// ppMap(M) gets: d = ski areas [id, name, state, lon, lat, 1-day, 3-day, 5-day inches], r = regions [name, [w,s,e,n]],
// s = state names, win = {hours: picture url}, vec = {hours: band file url} (optional), vak = {hours: Alaska band file url} (optional),
// b = picture bounds [w,s,e,n], hsb = terrain tile bounds,
// stops = [[inches, colour]...], geo = map_geo.json url, sn = stations.json url (or absent).
function ppMap(M) {
  const $ = id => document.getElementById(id);
  const esc = s => String(s).replace(/[&<>"]/g, c => ({'&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;'}[c]));
  const heat = x => x < 1 ? '' : x < 4 ? ' h1' : x < 8 ? ' h2' : x < 12 ? ' h3' : x < 18 ? ' h4' : ' h5';
  const dark = matchMedia('(prefers-color-scheme: dark)').matches;
  const KEY = {24: 'a', 72: 'b', 120: 'c'}, IDX = {24: 5, 72: 6, 120: 7};
  const NAME = {24: 'Next 24 hours', 72: 'Next 3 days', 120: 'Next 5 days'};
  let win = 120, sel = null;
  const base = location.href.replace(/[#?].*$/, '').replace(/[^/]*$/, '');
  const [w, s, e, n] = M.b;
  const corners = [[w, n], [e, n], [e, s], [w, s]];
  const pts = {type: 'FeatureCollection', features: M.d.map((d, i) => ({type: 'Feature', id: i,
    properties: {id: d[0], n: d[1], a: d[5], b: d[6], c: d[7]}, geometry: {type: 'Point', coordinates: [d[3], d[4]]}}))};
  const C = dark
    ? {sea: '#0a1222', land: '#1a2740', line: '#8fa0c0', nation: '#b9c6de', town: '#f4f4f5', halo: '#0a1222', state: '#8a9abb', zero: '#6b7a99', ring: '#0a1222'}
    : {sea: '#c9d8ec', land: '#eef1f5', line: '#5b5b66', nation: '#3d4a63', town: '#0a0a0a', halo: '#ffffff', state: '#6f7c94', zero: '#71717a', ring: '#ffffff'};
  // colour for an amount: the same stops as the snow pictures and the legend
  const col = k => ['step', ['get', k], C.zero, ...M.stops.flatMap(([x, c]) => [x, c])];
  const ink = k => ['step', ['get', k], '#0b1b3a', 6, '#ffffff'];
  const lbl = k => ['concat', ['get', 'n'], '  ', ['to-string', ['get', k]], '″'];
  const rad = k => ['interpolate', ['linear'], ['zoom'], 3, ['case', ['>=', ['get', k], 1], 3.4, 2.2], 9, ['case', ['>=', ['get', k], 1], 7.5, 5]];
  // labels: only the bigger totals when zoomed out, every ski area with an inch or more once zoomed in
  const labf = k => ['>=', ['get', k], ['step', ['zoom'], 6, 5, 3, 6.5, 1]];
  const towns = ['all', ['==', ['get', 'k'], 'town'], ['any', ['==', ['get', 't'], 1], ['>=', ['zoom'], 5.8]]];

  // MapLibre needs WebGL; a few browsers have it turned off. Then the page shows the snow picture and the list instead.
  let map = null, box = M.r[0][1];
  try {
  map = new maplibregl.Map({
    container: 'map', bounds: M.r[0][1], fitBoundsOptions: {padding: 16}, minZoom: 2.3, maxZoom: 11,
    maxBounds: [[-179, 5], [-30, 74]], dragRotate: false, pitchWithRotate: false, touchPitch: false,
    attributionControl: false, renderWorldCopies: false, fadeDuration: 150,
    style: {
      version: 8,
      glyphs: base + 'fonts/{fontstack}/{range}.pbf',
      sources: {
        geo: {type: 'geojson', data: M.geo},
        hs: {type: 'raster', tiles: [base + 'tiles/hs/{z}/{x}/{y}.webp'], tileSize: 256, minzoom: 3, maxzoom: 7, bounds: M.hsb},
        ...(M.hs8 ? {hs8: {type: 'raster', tiles: [base + 'tiles/hs8/{z}/{x}/{y}.webp'], tileSize: 256, minzoom: 8, maxzoom: 8, bounds: M.hs8}} : {}),
        snow: {type: 'image', url: M.win[win], coordinates: corners},
        ...(M.vec ? {bands: {type: 'geojson', data: M.vec[win], tolerance: 0.25, buffer: 64}} : {}),
        // Alaska: NOAA's separate Alaska grid of the same blend, drawn the same way
        ...(M.vec && M.vak ? {bandsak: {type: 'geojson', data: M.vak[win] || M.vak[120], tolerance: 0.25, buffer: 64}} : {}),
        pts: {type: 'geojson', data: pts}
      },
      layers: [
        {id: 'sea', type: 'background', paint: {'background-color': C.sea}},
        {id: 'land', type: 'fill', source: 'geo', filter: ['==', ['get', 'k'], 'land'], paint: {'fill-color': C.land}},
        {id: 'hs', type: 'raster', source: 'hs', paint: {'raster-opacity': dark ? .95 : 1, 'raster-fade-duration': 0}},
        // finer terrain for the western mountains once zoomed in (tiles/hs8, same source and credit as tiles/hs)
        ...(M.hs8 ? [{id: 'hs8', type: 'raster', source: 'hs8', minzoom: 7.6, paint: {'raster-opacity': dark ? .95 : 1, 'raster-fade-duration': 0}}] : []),
        // snowfall: sharp vector bands when the build made them (snowmap-*-bands.json), else the picture
        ...(M.vec ? [
          {id: 'off', type: 'fill', source: 'bands', filter: ['has', 'off'], paint: {'fill-color': C.zero, 'fill-opacity': .14}},
          {id: 'bandfill', type: 'fill', source: 'bands', filter: ['has', 'v'],
            paint: {'fill-color': ['get', 'c'], 'fill-antialias': true,
              'fill-opacity': ['interpolate', ['linear'], ['get', 'v'], 1, .55, 6, .7, 12, .76, 60, .82]}},
          {id: 'bandline', type: 'line', source: 'bands', filter: ['has', 'v'], minzoom: 4.5,
            paint: {'line-color': ['get', 'c'], 'line-opacity': .85, 'line-width': ['interpolate', ['linear'], ['zoom'], 5, .3, 10, 1]}},
          ...(M.vak ? [
            {id: 'bandfillak', type: 'fill', source: 'bandsak', filter: ['has', 'v'],
              paint: {'fill-color': ['get', 'c'], 'fill-antialias': true,
                'fill-opacity': ['interpolate', ['linear'], ['get', 'v'], 1, .55, 6, .7, 12, .76, 60, .82]}},
            {id: 'bandlineak', type: 'line', source: 'bandsak', filter: ['has', 'v'], minzoom: 4.5,
              paint: {'line-color': ['get', 'c'], 'line-opacity': .85, 'line-width': ['interpolate', ['linear'], ['zoom'], 5, .3, 10, 1]}}
          ] : [])
        ] : [{id: 'snow', type: 'raster', source: 'snow', paint: {'raster-opacity': .88, 'raster-resampling': 'linear', 'raster-fade-duration': 0}}]),
        {id: 'state', type: 'line', source: 'geo', filter: ['==', ['get', 'k'], 'state'],
          paint: {'line-color': C.line, 'line-opacity': .5, 'line-width': ['interpolate', ['linear'], ['zoom'], 3, .5, 8, 1.2]}},
        {id: 'nation', type: 'line', source: 'geo', filter: ['==', ['get', 'k'], 'nation'],
          paint: {'line-color': C.nation, 'line-opacity': .6, 'line-width': ['interpolate', ['linear'], ['zoom'], 3, .7, 8, 1.6]}},
        {id: 'statename', type: 'symbol', source: 'geo', minzoom: 4.2, maxzoom: 7.5, filter: ['==', ['get', 'k'], 'statename'],
          layout: {'text-field': ['get', 'n'], 'text-font': ['Noto Sans Medium'], 'text-size': 11, 'text-letter-spacing': .15, 'text-max-width': 8},
          paint: {'text-color': C.state, 'text-halo-color': C.halo, 'text-halo-width': 1, 'text-opacity': .75}},
        {id: 'towndot', type: 'circle', source: 'geo', filter: towns,
          paint: {'circle-radius': 2, 'circle-color': C.town, 'circle-stroke-color': C.halo, 'circle-stroke-width': 1}},
        {id: 'town', type: 'symbol', source: 'geo', filter: towns,
          layout: {'text-field': ['get', 'n'], 'text-font': ['Noto Sans Regular'], 'text-size': ['interpolate', ['linear'], ['zoom'], 3, 10.5, 8, 13],
            'text-variable-anchor': ['left', 'right'], 'text-radial-offset': .45, 'text-justify': 'auto', 'symbol-sort-key': ['get', 't']},
          paint: {'text-color': C.town, 'text-halo-color': C.halo, 'text-halo-width': 1.4, 'text-opacity': .85}},
        {id: 'sel', type: 'circle', source: 'pts', filter: ['==', ['get', 'id'], ''],
          paint: {'circle-radius': ['interpolate', ['linear'], ['zoom'], 3, 9, 9, 15], 'circle-color': 'rgba(0,0,0,0)', 'circle-stroke-color': '#f59e0b', 'circle-stroke-width': 3}},
        {id: 'dot', type: 'circle', source: 'pts',
          paint: {'circle-radius': rad('c'), 'circle-color': col('c'), 'circle-stroke-color': C.ring, 'circle-stroke-width': 1.2}},
        {id: 'lab', type: 'symbol', source: 'pts', minzoom: 3, filter: labf('c'),
          layout: {'text-field': lbl('c'), 'text-font': ['Noto Sans Medium'], 'text-size': ['interpolate', ['linear'], ['zoom'], 3, 10.5, 9, 12.5], 'text-max-width': 14,
            'text-variable-anchor': ['left', 'right', 'top', 'bottom'], 'text-radial-offset': .9, 'text-justify': 'auto',
            'icon-image': 'pill', 'icon-text-fit': 'both', 'icon-text-fit-padding': [0, 3, 0, 3],
            'symbol-sort-key': ['-', 0, ['get', 'c']], 'text-padding': 3},
          paint: {'text-color': ink('c'), 'icon-color': col('c'), 'icon-halo-color': C.ring, 'icon-halo-width': 1}}
      ]
    }
  });
  } catch (err) {
    console.warn('map: interactive map unavailable,', err && err.message);
    map = null;
  }
  if (map) {
  // rounded label background, tinted per label (signed-distance-field image), added when the style first asks for it
  map.on('styleimagemissing', ev => {
    if (ev.id !== 'pill' || map.hasImage('pill')) return;
    const r = 8, z = 2 * r + 2, cv = document.createElement('canvas');
    cv.width = cv.height = z;
    const g = cv.getContext('2d');
    g.fillStyle = '#fff'; g.beginPath();
    g.moveTo(1 + r, 1); g.arcTo(z - 1, 1, z - 1, z - 1, r); g.arcTo(z - 1, z - 1, 1, z - 1, r); g.arcTo(1, z - 1, 1, 1, r); g.arcTo(1, 1, z - 1, 1, r);
    g.fill();
    map.addImage('pill', g.getImageData(0, 0, z, z), {sdf: true, stretchX: [[r, r + 2]], stretchY: [[r, r + 2]], content: [3, 3, z - 3, z - 3]});
  });

  map.addControl(new maplibregl.NavigationControl({showCompass: false}), 'top-right');
  map.addControl(new maplibregl.AttributionControl({compact: true, customAttribution:
    'Snow: NOAA NBM · Stations: USDA NRCS SNOTEL · Terrain: USGS, NOAA, NRCan, INEGI via AWS Terrain Tiles · Lines: Natural Earth · Ski areas © OpenStreetMap contributors'}), 'bottom-right');
  // start with the credits folded into the (i) button so they don't sit on the map
  map.once('load', () => document.querySelectorAll('.maplibregl-ctrl-attrib.maplibregl-compact-show').forEach(el => el.classList.remove('maplibregl-compact-show')));
  map.touchZoomRotate.disableRotation();
  map.keyboard.disableRotation();
  } else {
    // a flat picture: land, the snowfall image and the lines, all in the picture's own web-mercator frame
    const W = 1000, my = la => Math.log(Math.tan(Math.PI / 4 + la * Math.PI / 360)), H = Math.round(W * (my(n) - my(s)) / ((e - w) * Math.PI / 180));
    const P = ([lo, la]) => `${((lo - w) / (e - w) * W).toFixed(1)},${((my(n) - my(la)) / (my(n) - my(s)) * H).toFixed(1)}`;
    $('map').innerHTML = `<svg id="still" viewBox="0 0 ${W} ${H}" preserveAspectRatio="xMidYMid meet" role="img" aria-label="Forecast snowfall"><g id="sl"></g>`
      + `<image id="stillimg" href="${M.win[win]}" x="0" y="0" width="${W}" height="${H}" preserveAspectRatio="none" opacity=".9"/><g id="sb"></g></svg>`
      + `<p class="nogl">This browser can't draw the moving map (WebGL is turned off), so here is the snowfall picture. The ski area list below still works.</p>`;
    fetch(M.geo).then(r => r.json()).then(g => {
      let land = '', lines = '';
      for (const f of g.features) {
        const k = f.properties.k, c = f.geometry.coordinates;
        if (k === 'land') land += c.map(r => 'M' + r.map(P).join('L') + 'Z').join('');
        else if (k === 'state' || k === 'nation') lines += 'M' + c.map(P).join('L');
      }
      $('sl').innerHTML = `<path d="${land}" fill="${C.land}"/>`;
      $('sb').innerHTML = `<path d="${lines}" fill="none" stroke="${C.line}" stroke-opacity=".5" stroke-width=".6"/>`;
    }).catch(() => {});
    for (const el of document.querySelectorAll('#mb .lgd')) el.style.bottom = '58px';
  }

  // ----- the 24 h / 3 day / 5 day switch -----
  function setWin(h) {
    win = h;
    const k = KEY[h];
    document.querySelectorAll('#wins button').forEach(b => b.setAttribute('aria-pressed', String(+b.dataset.w === h)));
    $('lgt').textContent = NAME[h];
    if (!map) { $('stillimg').setAttribute('href', M.win[h]); list(); return; }
    if (M.vec && M.vak && M.vak[h] && map.getSource('bandsak')) map.getSource('bandsak').setData(M.vak[h]);
    if (M.vec) map.getSource('bands').setData(M.vec[h]); else map.getSource('snow').updateImage({url: M.win[h], coordinates: corners});
    map.setPaintProperty('dot', 'circle-color', col(k));
    map.setPaintProperty('dot', 'circle-radius', rad(k));
    map.setFilter('lab', labf(k));
    map.setLayoutProperty('lab', 'text-field', lbl(k));
    map.setLayoutProperty('lab', 'symbol-sort-key', ['-', 0, ['get', k]]);
    map.setPaintProperty('lab', 'text-color', ink(k));
    map.setPaintProperty('lab', 'icon-color', col(k));
    if (sel) show(sel, false);
    list();
  }
  const wire = () => document.querySelectorAll('#wins button').forEach(b => b.addEventListener('click', () => setWin(+b.dataset.w)));
  if (map) map.on('load', wire); else wire();
  for (const h of [24, 72]) if (M.vec) { if (map) map.once('idle', () => { fetch(M.vec[h]).catch(() => {}); if (M.vak && M.vak[h]) fetch(M.vak[h]).catch(() => {}); }); } else new Image().src = M.win[h];   // fetch the others early so the switch is quick

  // ----- tap a ski area -----
  const card = $('pick');
  function show(d, move) {
    sel = d;
    if (map) map.setFilter('sel', ['==', ['get', 'id'], d[0]]);
    if (map && map.getLayer('snsel')) map.setFilter('snsel', ['==', ['get', 'id'], '']);
    const v = (lab, x, h) => `<span class="${h === win ? 'on' : ''}"><i>${lab}</i>${x}″</span>`;
    card.innerHTML = `<button type="button" class="x" aria-label="Close">×</button><div class="pn"><b>${esc(d[1])}</b><small>${esc(M.s[d[2]] || d[2])}</small></div>`
      + `<a class="go" href="snow/${d[0]}.html">Full forecast ›</a><div class="pv">${v('24 hours', d[5], 24)}${v('3 days', d[6], 72)}${v('5 days', d[7], 120)}</div>`;
    delete card.dataset.sn;
    card.hidden = false;
    card.querySelector('.x').onclick = close;
    if (move && map) map.easeTo({center: [d[3], d[4]], zoom: Math.max(map.getZoom(), 7.5), offset: [0, -card.offsetHeight / 2], duration: 700});
  }
  function close() {
    sel = null;
    delete card.dataset.sn;
    card.hidden = true;
    if (map) map.setFilter('sel', ['==', ['get', 'id'], '']);
    if (map && map.getLayer('snsel')) map.setFilter('snsel', ['==', ['get', 'id'], '']);
    if (location.hash) history.replaceState(null, '', location.pathname);
  }
  if (map) map.on('click', ev => {
    const p = ev.point, r = 16;
    const hits = map.queryRenderedFeatures([[p.x - r, p.y - r], [p.x + r, p.y + r]], {layers: snOn ? ['dot', 'lab', 'sndot'] : ['dot', 'lab']});
    if (!hits.length) { if (sel) close(); return; }
    let best = null, bd = 1e12;
    for (const f of hits) {   // the nearest dot wins; a label counts as a direct hit
      const q = map.project(f.geometry.coordinates), dd = f.layer.id === 'lab' ? -1 : (q.x - p.x) ** 2 + (q.y - p.y) ** 2;
      if (dd < bd) { bd = dd; best = f; }
    }
    if (best.layer.id === 'sndot') { const x = SN.find(q => q[0] === best.properties.id); if (x) showSn(x); return; }
    const d = M.d.find(x => x[0] === best.properties.id);
    if (d) { show(d, false); history.replaceState(null, '', '#' + d[0]); }
  });
  if (map) for (const l of ['dot', 'lab', 'sndot']) {
    map.on('mouseenter', l, () => { map.getCanvas().style.cursor = 'pointer'; });
    map.on('mouseleave', l, () => { map.getCanvas().style.cursor = ''; });
  }

  // ----- snow stations: measured depth at SNOTEL sites, loaded the first time the layer is switched on -----
  let SN = null, snOn = false;
  const snt = $('snt');
  const DEPTH = [[1, '#a5f3fc'], [12, '#5eead4'], [24, '#14b8a6'], [48, '#0f766e'], [96, '#134e4a']];
  const dcol = ['step', ['get', 'd'], dark ? '#475569' : '#cbd5e1', ...DEPTH.flat()];
  function snVis() {
    snt.setAttribute('aria-pressed', String(snOn));
    for (const l of ['sndot', 'snlab', 'snsel']) if (map.getLayer(l)) map.setLayoutProperty(l, 'visibility', snOn ? 'visible' : 'none');
    if (!snOn && card.dataset.sn) close();
    const lg = $('snlg');
    if (lg) { lg.hidden = !snOn; lg.innerHTML = '<b>◆ Snow depth</b>' + DEPTH.map(([v, c], i) => `<i style="background:${c}"></i>${v}${i === DEPTH.length - 1 ? '+' : ''}″`).join(''); }
  }
  function addSn() {
    const z = 18, cv = document.createElement('canvas');
    cv.width = cv.height = z;
    const g = cv.getContext('2d');
    g.fillStyle = '#fff'; g.beginPath(); g.moveTo(z / 2, 1); g.lineTo(z - 1, z / 2); g.lineTo(z / 2, z - 1); g.lineTo(1, z / 2); g.closePath(); g.fill();
    if (!map.hasImage('dia')) map.addImage('dia', g.getImageData(0, 0, z, z), {sdf: true});
    map.addSource('sn', {type: 'geojson', data: {type: 'FeatureCollection', features: SN.map((x, i) => ({type: 'Feature', id: i,
      properties: {id: x[0], d: x[6]}, geometry: {type: 'Point', coordinates: [x[3], x[4]]}}))}});
    const size = ['interpolate', ['linear'], ['zoom'], 3, .6, 9, 1.2];
    map.addLayer({id: 'snsel', type: 'circle', source: 'sn', filter: ['==', ['get', 'id'], ''],
      paint: {'circle-radius': ['interpolate', ['linear'], ['zoom'], 3, 9, 9, 15], 'circle-color': 'rgba(0,0,0,0)', 'circle-stroke-color': '#f59e0b', 'circle-stroke-width': 3}}, 'sel');
    map.addLayer({id: 'sndot', type: 'symbol', source: 'sn',
      layout: {'icon-image': 'dia', 'icon-size': size, 'icon-allow-overlap': true, 'symbol-sort-key': ['get', 'd']},
      paint: {'icon-color': dcol, 'icon-halo-color': C.ring, 'icon-halo-width': 1.2}}, 'sel');
    map.addLayer({id: 'snlab', type: 'symbol', source: 'sn', minzoom: 6.5,
      layout: {'text-field': ['concat', ['to-string', ['get', 'd']], '″'], 'text-font': ['Noto Sans Medium'], 'text-size': 11,
        'text-anchor': 'top', 'text-offset': [0, .8], 'text-padding': 2},
      paint: {'text-color': dark ? '#99f6e4' : '#115e59', 'text-halo-color': C.halo, 'text-halo-width': 1.4}}, 'sel');
  }
  function showSn(x) {
    sel = null;
    map.setFilter('sel', ['==', ['get', 'id'], '']);
    map.setFilter('snsel', ['==', ['get', 'id'], x[0]]);
    const ch = x[7] == null ? '–' : (x[7] > 0 ? '+' : x[7] < 0 ? '−' : '') + Math.abs(x[7]) + '″';
    const when = x[9] ? new Date(x[9] + 'T12:00').toLocaleDateString('en-US', {month: 'short', day: 'numeric'}) : '';
    card.innerHTML = `<button type="button" class="x" aria-label="Close">×</button><div class="pn"><b>${esc(x[1])}</b>`
      + `<small>SNOTEL station · ${esc(M.s[x[2]] || x[2])}${x[5] ? ' · ' + Number(x[5]).toLocaleString() + ' ft' : ''}${when ? ' · measured ' + when : ''}</small></div>`
      + `<a class="go" href="index.html?add=${encodeURIComponent(x[0])}">+ My places</a>`
      + `<div class="pv sv3"><span><i>Snow depth</i>${x[6]}″</span><span><i>Last 3 days</i>${ch}</span><span><i>Water vs normal</i>${x[8] == null ? '–' : x[8] + '%'}</span></div>`;
    card.dataset.sn = '1';
    card.hidden = false;
    card.querySelector('.x').onclick = close;
  }
  if (map && M.sn) {
    snt.hidden = false;
    snt.addEventListener('click', () => {
      snOn = !snOn;
      if (SN || !snOn) { snVis(); return; }
      snt.setAttribute('aria-pressed', 'true');
      fetch(M.sn).then(r => r.json()).then(j => { SN = j.s; if (!map.getSource('sn')) addSn(); snVis(); })
        .catch(() => { snOn = false; snVis(); });
    });
  }

  // ----- "most snow in this view" -----
  function list() {
    const i = IDX[win], inView = map ? (b => p => b.contains(p))(map.getBounds()) : p => p[0] >= box[0] && p[1] >= box[1] && p[0] <= box[2] && p[1] <= box[3];
    const t = M.d.filter(d => inView([d[3], d[4]]) && d[i] >= 1).sort((x, y) => y[i] - x[i]).slice(0, 10);
    $('toph').textContent = 'Most snow in this view, ' + NAME[win].toLowerCase();
    $('top').innerHTML = t.length ? t.map(d => `<li><a href="snow/${d[0]}.html">${esc(d[1])}<small>${esc(M.s[d[2]] || d[2])}</small></a>`
      + `<button type="button" class="find" data-id="${esc(d[0])}" aria-label="Show ${esc(d[1])} on the map">Map</button><span class="chip${heat(d[i] / (win / 48))}">${d[i]}″</span></li>`).join('')
      : '<li class="mut">No ski area in this view expects an inch or more.</li>';
  }
  $('top').addEventListener('click', ev => {
    const b = ev.target.closest('.find'), d = b && M.d.find(x => x[0] === b.dataset.id);
    if (!d) return;
    if (map) $('mb').scrollIntoView({behavior: 'smooth', block: 'start'});
    show(d, true);
    history.replaceState(null, '', '#' + d[0]);
  });
  let lt = 0;
  if (map) map.on('moveend', () => { clearTimeout(lt); lt = setTimeout(list, 60); });

  // ----- regions -----
  const rb = $('regs');
  rb.innerHTML = M.r.map(([nm], i) => `<button type="button" data-r="${i}" aria-pressed="${i === 0}">${esc(nm)}</button>`).join('');
  const press = b => rb.querySelectorAll('button').forEach(x => x.setAttribute('aria-pressed', String(x === b)));
  rb.addEventListener('click', ev => {
    const b = ev.target.closest('button');
    if (!b) return;
    press(b);
    if (sel) close();
    box = M.r[+b.dataset.r][1];
    if (map) map.fitBounds(box, {padding: 20, duration: 700}); else list();
  });
  if (map) map.on('dragstart', () => press(null));

  // ----- links to one ski area (map.html#alta-ut) -----
  function fromHash() {
    const d = M.d.find(x => x[0] === decodeURIComponent(location.hash.slice(1)));
    if (d) { press(null); show(d, true); }
  }
  addEventListener('hashchange', fromHash);
  if (!map) { list(); fromHash(); return; }
  map.on('load', () => { list(); fromHash(); });
  map.on('error', ev => console.warn('map:', ev.error && ev.error.message));
}
